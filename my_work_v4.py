from moviepy.editor import *
# from moviepy.video.io.VideoFileClip import VideoFileClip
# 添加PaddleOCR相关库
from paddleocr import PaddleOCR
import os
import cv2
import json  # 添加json库
import json
import os
from hehe_ocr import CommonOcr
from v2t import get_video_text
from model_adjust import model_worker_gpt, model_worker_ds
from download_video import download_files
import requests
import time
import logging
from loguru import logger
from judge_ocr_distance import get_ocr_result

import json
import Levenshtein
from fuzzywuzzy import fuzz

# 设置 PaddleOCR 日志级别为 WARNING（只输出警告和更严重的错误）
logging.getLogger('ppocr').setLevel(logging.WARNING)
# # 关闭ppocr的日志输出
# logging.getLogger('ppocr').setLevel(logging.CRITICAL)

def deduplicate_ocr_texts_by_blocks(json_file_path, distance_threshold=2, similarity_threshold=90, method="levenshtein"):
    """
    使用分块处理方式去重OCR文本。
    
    Args:
        json_file_path (str): JSON文件路径。
        distance_threshold (int): 编辑距离阈值，用于决定是否将文本归入同一个块。
        similarity_threshold (int): 模糊匹配相似度阈值，用于决定是否将文本归入同一个块。
        method (str): 相似度计算方法，可选 "levenshtein" 或 "fuzzy"。
    
    Returns:
        list: 去重后的文本列表，每个元素是块中置信度最高的文本。
    """
    try:
        with open(json_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        blocks = []  # 存储文本块
        
        for item in data:
            text = item.get('texts')
            confidence = item.get('confidence', 0)
            frame = item.get('frame')
            timestamp = item.get('timestamp')
            role = item.get('role')
            
            if not text:
                continue
                
            # 如果还没有块，创建第一个块
            if not blocks:
                blocks.append([{'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp, 'role': role}])
                continue
            
            # 检查当前文本是否与最近块中的文本相似
            is_similar = False
            for block in blocks[-1:]: # 只检查最后一个块
                representative = block[0]  # 使用块中的第一个元素作为比较对象
                
                if method == "levenshtein":
                    distance = Levenshtein.distance(text, representative['text'])
                    is_similar = distance <= distance_threshold
                else:  # fuzzy
                    similarity = fuzz.ratio(text, representative['text'])
                    is_similar = similarity >= similarity_threshold
                
                if is_similar:
                    block.append({'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp, 'role': role})
                    break
            
            # 如果与现有块都不相似，创建新块
            if not is_similar:
                blocks.append([{'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp,'role': role}])
        
        # 从每个块中选择置信度最高的文本作为代表
        result = []
        for block in blocks:
            representative = max(block, key=lambda x: x['confidence'])
            result.append({
                'text': representative['text'],
                'confidence': representative['confidence'],
                'frame': representative['frame'],
                'timestamp': representative['timestamp'],
                'role': representative['role'],
                'occurrences': len(block)  # 添加出现次数信息
            })
        
        return result
    
    except FileNotFoundError:
        logger.info(f"错误：文件未找到：{json_file_path}")
        return None
    except json.JSONDecodeError:
        logger.info(f"错误：无法解码 JSON 文件：{json_file_path}")
        return None
    except Exception as e:
        logger.info(f"发生错误：{e}")
        return None


def clip_video(video_path,subtitle_area):
    # 加载视频
    clip = VideoFileClip(video_path)
    logger.info("Ori FPS:{} Duration:{} Height:{} Width:{}".format(clip.fps, clip.duration, clip.w, clip.h))
    # crop() 方法用于裁剪视频。它的参数如下：
    # x1：裁剪区域左上角的横坐标（以像素为单位）。 ￼
    # y1：裁剪区域左上角的纵坐标。 ￼
    # x2：裁剪区域右下角的横坐标。
    # y2：裁剪区域右下角的纵坐标。 ￼
    # width：裁剪区域的宽度。
    # height：裁剪区域的高度。 ￼
    # x_center：裁剪区域中心的横坐标。
    # y_center：裁剪区域中心的纵坐标。 ￼
    # cut_clip = clip.crop(x1=50, y1=60, x2=460, y2=275) 这将裁剪出从坐标 (50, 60) 到 (460, 275) 的矩形区域。
    #   cut_clip = clip.crop(x1=10, y1=20, width=200, height=100)  这将从坐标 (10, 20) 开始，裁剪出宽 200 像素，高 100 像素的区域。
    #   cut_clip = clip.crop(x_center=300, y_center=400, width=50, height=150)  这将在中心点 (300, 400) 处，裁剪出宽 50 像素，高 150 像素的区域。

    # 剪裁视频
    cut_clip = clip.crop(x_center=subtitle_area[0], y_center=subtitle_area[1], width=subtitle_area[2], height=subtitle_area[3])
    cut_clip = cut_clip.set_fps(2)
    logger.info("Cut FPS:{} Duration:{} Height:{} Width:{}".format(cut_clip.fps, cut_clip.duration, cut_clip.w, cut_clip.h))

    # 保存剪裁后的视频
    output_path = f'{"/".join(video_path.split("/")[:-1])}/{video_path.split("/")[-2]}_clip.{video_path.split("/")[-1].split(".")[-1]}'
    logger.info("已关闭Moviepy的日志输出")
    cut_clip.write_videofile(output_path, codec='libx264',logger=None)
    logger.info(f"视频抽帧完成，剪裁后的视频已保存至: {output_path}")
    return output_path,clip.fps


def deduplicate_ocr_texts(ocr_json, distance_threshold=2, similarity_threshold=90, method="levenshtein"):
    """
    使用分块处理方式去重OCR文本。
    
    Args:
        json_file_path (str): JSON文件路径。
        distance_threshold (int): 编辑距离阈值，用于决定是否将文本归入同一个块。
        similarity_threshold (int): 模糊匹配相似度阈值，用于决定是否将文本归入同一个块。
        method (str): 相似度计算方法，可选 "levenshtein" 或 "fuzzy"。
    
    Returns:
        list: 去重后的文本列表，每个元素是块中置信度最高的文本。
    """
    try:
        data = ocr_json
        
        blocks = []  # 存储文本块
        
        for item in data:
            text = item.get('texts')
            confidence = item.get('confidence', 0)
            frame = item.get('frame')
            timestamp = item.get('timestamp')
            
            if not text:
                continue
                
            # 如果还没有块，创建第一个块
            if not blocks:
                blocks.append([{'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp}])
                continue
            
            # 检查当前文本是否与最近块中的文本相似
            is_similar = False
            for block in blocks[-1:]: # 只检查最后一个块
                representative = block[0]  # 使用块中的第一个元素作为比较对象
                
                if method == "levenshtein":
                    distance = Levenshtein.distance(text, representative['text'])
                    is_similar = distance <= distance_threshold
                else:  # fuzzy
                    similarity = fuzz.ratio(text, representative['text'])
                    is_similar = similarity >= similarity_threshold
                
                if is_similar:
                    block.append({'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp})
                    break
            
            # 如果与现有块都不相似，创建新块
            if not is_similar:
                blocks.append([{'text': text, 'confidence': confidence, 'frame': frame, 'timestamp': timestamp}])
        
        # 从每个块中选择置信度最高的文本作为代表
        result = []
        for block in blocks:
            representative = max(block, key=lambda x: x['confidence'])
            result.append({
                'text': representative['text'],
                'confidence': representative['confidence'],
                'frame': representative['frame'],
                'timestamp': representative['timestamp'],
                'occurrences': len(block)  # 添加出现次数信息
            })
        
        return result
    except Exception as e:
        logger.info(f"发生错误：{e}")
        return None


def recognize_text_from_video(clip_video_path,video_path,subtitle_area,ori_fps):
    logger.info("开始识别视频字幕")
    
    # 初始化PaddleOCR，使用中文识别模型
    logger.info("初始化PaddleOCR...")
    ocr = PaddleOCR(use_angle_cls=True, lang="ch")
    # 创建输出目录
    output_path = f'{"/".join(clip_video_path.split("/")[:-1])}/{clip_video_path.split("/")[-2]}_clip/'
    logger.info(f"创建帧输出目录: {output_path}")
    os.makedirs(output_path, exist_ok=True)
    text_results = []


    # 打开视频文件
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    # 帧计数器
    frame_count = 0
    while cap.isOpened():
        frame_count += 1
        # logger.info(f"处理第 {frame_count}/{total_frames} 帧...")

        # # 当前帧在原视频中第几帧
        # temp = frame_count / 2
        # timestamp = int(temp * ori_fps)

        # 计算当前帧的时间戳
        timestamp = frame_count / fps
        # 按顺序读取视频帧
        ret, frame = cap.read()
        if not ret:
            break

        # 保存当前帧为图像文件
        frame_filename = os.path.join(output_path, f'frame_{frame_count}.jpg')
        gray_image = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        cv2.imwrite(frame_filename, gray_image)

        # 合合ocr识别
        co_obj = CommonOcr(img_path=frame_filename)
        ori_hh_result = json.loads(co_obj.recognize())
        # 启用距离矫正
        hh_result = get_ocr_result(ori_hh_result,"合合ocr",subtitle_area)

        if not hh_result["result"]["pages"][0]["lines"]:
            continue
        hh_text = hh_result["result"]["pages"][0]["lines"][0]["text"]
        hh_score = hh_result["result"]["pages"][0]["lines"][0]["score"]

        # 使用PaddleOCR进行识别
        ori_pp_result = ocr.ocr(frame_filename, cls=True)
        # 启用距离矫正
        pp_result = get_ocr_result(ori_pp_result,"paddleocr",subtitle_area)
        if not pp_result[0]:
            continue
        pp_text = pp_result[0][0][1][0]
        pp_score = pp_result[0][0][1][1]
        
        if len(hh_text) > len(pp_text):
            text = hh_text
            score = hh_score
            role = "合合OCR"
        elif len(pp_text) > len(hh_text):
            text = pp_text
            score = pp_score
            role = "PaddleOCR"
        elif pp_score > hh_score:
            text = pp_text
            score = pp_score
            role = "PaddleOCR"
        else:
            text = hh_text
            score = hh_score
            role = "合合OCR"

        text_results.append({
                    "frame": frame_count,
                    "timestamp": timestamp,
                    "texts": text,
                    "confidence": score,
                    "role": role
                })
    cap.release()
    logger.info(f"识别出的字幕总数: {len(text_results)}")

    # 保存识别结果到文本文件
    output_text_path = f'{"/".join(clip_video_path.split("/")[:-1])}/{clip_video_path.split("/")[-2]}_clip.txt'
    with open(output_text_path, 'w', encoding='utf-8') as f:
        f.write("视频字幕识别结果：\n\n")
        for result in text_results:
            f.write(f"帧: {result['frame']},\n 时间: {result['timestamp']:.2f}秒\n")
            f.write(f"文本: {result['texts']},\n 置信度: {result['confidence']:.4f}\n")
            f.write(f"ocr方法: {result['role']}\n")
            f.write("==============================================\n")
    logger.info(f"文字识别完成，结果已保存至: {output_text_path}")

    # 将字幕保存为JSON文件
    json_output_path = f'{"/".join(clip_video_path.split("/")[:-1])}/{clip_video_path.split("/")[-2]}_clip.json'
    with open(json_output_path, 'w', encoding='utf-8') as json_file:
        json.dump(text_results, json_file, ensure_ascii=False, indent=4)
    logger.info(f"字幕已保存为JSON文件: {json_output_path}")

    return json_output_path




def upload_files(file_path):
    # 定义URL
    url = "http://weixin.5rs.me/raysserve/v1.0/readArticle/obsUpload"
    # 定义文件和字符串参数
    files = {
        'file': ('demo.json', open(file_path, 'rb'), 'file/json')  # 假设文件类型为image/jpeg
    }
    data = {
    }

    # 发送POST请求
    response = requests.post(url, files=files, data=data)
    response.raise_for_status()  # 检查请求是否成功
    # 输出响应内容
    result = json.loads(response.text)
    # 关闭文件对象
    files['file'][1].close()
    return result["data"]["url"]

def get_subtitle(video_url,subtitle_area):
    start = time.time()
    video_path = download_files(video_url)
    output_path,ori_fps = clip_video(video_path=video_path,subtitle_area=subtitle_area)
    # 执行视频文字识别
    json_results_path = recognize_text_from_video(video_path,output_path,subtitle_area,ori_fps)
    # 文本去重
    logger.info("使用编辑距离方法分块去重")
    result_levenshtein = deduplicate_ocr_texts_by_blocks(json_results_path, method="levenshtein")
    ocr_result_list = []
    for i, item in enumerate(result_levenshtein, 1):
            ocr_result_list.append(item['text'])
    
    # 启用asr矫正
    asr_result = get_video_text(video_path)
    # 矫正后的文本，一个跟ocr_result_list一一对应的列表
    corrected_result = model_worker_gpt(str(ocr_result_list),asr_result)
    
    final_result = []
    # i为result_levenshtein的索引
    # j为corrected_result的索引
    i = 0
    j = 0
    logger.info("使用编辑距离对ocr识别的json文件进行去除杂质")
    while i < len(result_levenshtein):
        if Levenshtein.distance(corrected_result[j],result_levenshtein[i]['text'])>2:
            i+=1
        else:
            final_result.append(result_levenshtein[i])
            final_result[-1]["text"] = corrected_result[j]
            i+=1
            j+=1


    logger.info(f"共找到 {len(result_levenshtein)} 个不同的文本块")
    logger.info(f"最终结果：{corrected_result}")

    result_path = f'{"/".join(video_path.split("/")[:-1])}/result.json'
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(final_result, f, ensure_ascii=False, indent=4)
    logger.info(f"结果已保存为JSON文件: {result_path}")
    result_url = upload_files(result_path)
    logger.info(f"结果已上传，访问链接: {result_url}")
    return {
        "local_name":f"{video_path.split('/')[-2]}",
        "process_time":f"{time.time()-start:.2f}",
        "result_url":result_url,
    }




# if __name__ == "__main__":
#     video_url = "https://oss.raysgo.com/oss/upload/video/mp4/fb5bec32a9414f0580dc1762cdb8c4f3.mp4"
#     subtitle_area = [1000,1130,1800,100]
#     main(video_url=video_url,subtitle_area=subtitle_area)
    



