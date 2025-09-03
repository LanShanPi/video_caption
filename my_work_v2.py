import os
import uuid

import cv2
from moviepy.editor import *
# from moviepy.video.io.VideoFileClip import VideoFileClip
# 添加PaddleOCR相关库
from paddleocr import PaddleOCR

from hehe_ocr import CommonOcr
from model_adjust import model_worker_ds
from v2t import get_video_text

base_dir = 'result/'

import json
import Levenshtein
from fuzzywuzzy import fuzz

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
        print(f"错误：文件未找到：{json_file_path}")
        return None
    except json.JSONDecodeError:
        print(f"错误：无法解码 JSON 文件：{json_file_path}")
        return None
    except Exception as e:
        print(f"发生错误：{e}")
        return None


def clip_video(video_path):
    # 加载视频
    clip = VideoFileClip(video_path)
    print("Ori FPS:{} Duration:{} Height:{} Width:{}".format(clip.fps, clip.duration, clip.w, clip.h))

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
    cut_clip = clip.crop(x_center=1000, y_center=1130, width=1800, height=100)
    # cut_clip = clip.crop(x_center=864, y_center=875, width=1000, height=60)
    cut_clip = cut_clip.set_fps(2)
    print("Cut FPS:{} Duration:{} Height:{} Width:{}".format(cut_clip.fps, cut_clip.duration, cut_clip.w, cut_clip.h))

    # 保存剪裁后的视频
    output_path = f'{base_dir}{uuid.uuid4()}.mp4'
    cut_clip.write_videofile(output_path, codec='libx264')
    print(f"视频已保存至: {output_path}")
    return output_path


# 使用PaddleOCR识别视频中的文字
def recognize_text_from_video_pp(video_path):
    output_dir = 'output_frames'
    os.makedirs(output_dir, exist_ok=True)

    # 初始化PaddleOCR，使用中文识别模型
    ocr = PaddleOCR(use_angle_cls=True, lang="ch")
    # 读取视频
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    # 存储识别结果
    text_results = []
    frame_count = 0

    print(f"开始识别视频文字，总帧数: {total_frames}, FPS: {fps}")
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
        # 每帧都进行识别（也可以设置间隔，如每隔几帧识别一次）
        frame_count += 1
        print(f"处理第 {frame_count}/{total_frames} 帧...")
        # 当前帧所在时间
        timestamp = frame_count / fps
        # 保存当前帧为图像文件
        frame_filename = os.path.join(output_dir, f'frame_{frame_count}.jpg')
        cv2.imwrite(frame_filename, frame)
        # 进行OCR识别
        result = ocr.ocr(frame_filename, cls=True)
        if not result[0]:
            continue
        text = result[0][0][1][0]
        score = result[0][0][1][1]
        text_results.append({
            "frame": frame_count,
            "timestamp": timestamp,
            "texts": text,
            "confidence": score
        })
    
    cap.release()

    # 打印字幕列表
    print(f"识别出的字幕总数: {len(text_results)}")

    # 保存识别结果到文本文件
    output_text_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.txt'
    with open(output_text_path, 'w', encoding='utf-8') as f:
        f.write("视频字幕识别结果：\n\n")
        for result in text_results:
            f.write(f"帧: {result['frame']}, 时间: {result['timestamp']:.2f}秒\n")
            f.write(f"文本: {result['texts']}, 置信度: {result['confidence']:.4f}\n")
            f.write("\n")
    print(f"文字识别完成，结果已保存至: {output_text_path}")


    # 将字幕保存为JSON文件
    json_output_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.json'
    with open(json_output_path, 'w', encoding='utf-8') as json_file:
        json.dump(text_results, json_file, ensure_ascii=False, indent=4)

    print(f"字幕已保存为JSON文件: {json_output_path}")
    return json_output_path


# 使用合合OCR识别视频中的文字
def recognize_text_from_video_hh(video_path):
    # 创建输出目录
    output_dir = 'output_frames'
    os.makedirs(output_dir, exist_ok=True)

    text_results = []

    # 打开视频文件
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # 帧计数器
    frame_count = 0
    while cap.isOpened():
        frame_count += 1
        print(f"处理第 {frame_count}/{total_frames} 帧...")

        # 当前帧所在时间
        timestamp = frame_count / fps
        # 按顺序读取视频帧
        ret, frame = cap.read()
        if not ret:
            break

        # 保存当前帧为图像文件
        frame_filename = os.path.join(output_dir, f'frame_{frame_count}.jpg')
        cv2.imwrite(frame_filename, frame)
        # 合合ocr识别
        co_obj = CommonOcr(img_path=frame_filename)
        result = json.loads(co_obj.recognize())
        if not result["result"]["pages"][0]["lines"]:
            continue
        text = result["result"]["pages"][0]["lines"][0]["text"]
        score = result["result"]["pages"][0]["lines"][0]["score"]

        text_results.append({
                    "frame": frame_count,
                    "timestamp": timestamp,
                    "texts": text,
                    "confidence": score
                })
    
    cap.release()
    print(f"识别出的字幕总数: {len(text_results)}")
        

    # 保存识别结果到文本文件
    output_text_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.txt'
    with open(output_text_path, 'w', encoding='utf-8') as f:
        f.write("视频字幕识别结果：\n\n")
        for result in text_results:
            f.write(f"帧: {result['frame']}, 时间: {result['timestamp']:.2f}秒\n")
            f.write(f"文本: {result['texts']}, 置信度: {result['confidence']:.4f}\n")
            f.write("\n")
    print(f"文字识别完成，结果已保存至: {output_text_path}")


    # 将字幕保存为JSON文件
    json_output_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.json'
    with open(json_output_path, 'w', encoding='utf-8') as json_file:
        json.dump(text_results, json_file, ensure_ascii=False, indent=4)
    print(f"字幕已保存为JSON文件: {json_output_path}")

    return json_output_path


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
        print(f"发生错误：{e}")
        return None



def recognize_text_from_video(video_path):
    # 初始化PaddleOCR，使用中文识别模型
    ocr = PaddleOCR(use_angle_cls=True, lang="ch")

    # 创建输出目录
    output_dir = 'output_frames'
    os.makedirs(output_dir, exist_ok=True)
    text_results = []


    # 打开视频文件
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    # 帧计数器
    frame_count = 0
    while cap.isOpened():
        frame_count += 1
        print(f"处理第 {frame_count}/{total_frames} 帧...")

        # 当前帧所在时间
        timestamp = frame_count / fps
        # 按顺序读取视频帧
        ret, frame = cap.read()
        if not ret:
            break

        # 保存当前帧为图像文件
        frame_filename = os.path.join(output_dir, f'frame_{frame_count}.jpg')
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.medianBlur(gray, 5)

        # 自适应二值化
        binary = cv2.adaptiveThreshold(
            blurred, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, 21, 10  # 块大小和常数项
        )

        # 形态学开运算（消除小字体）
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
        cv2.imwrite(frame_filename, cleaned)

        # 合合ocr识别
        co_obj = CommonOcr(img_path=frame_filename)
        hh_result = json.loads(co_obj.recognize())
        if not hh_result["result"]["pages"][0]["lines"]:
            continue
        hh_text = hh_result["result"]["pages"][0]["lines"][0]["text"]
        hh_score = hh_result["result"]["pages"][0]["lines"][0]["score"]

        # 使用PaddleOCR进行识别
        pp_result = ocr.ocr(frame_filename, cls=True)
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
    print(f"识别出的字幕总数: {len(text_results)}")

    # 保存识别结果到文本文件
    output_text_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.txt'
    with open(output_text_path, 'w', encoding='utf-8') as f:
        f.write("视频字幕识别结果：\n\n")
        for result in text_results:
            f.write(f"帧: {result['frame']},\n 时间: {result['timestamp']:.2f}秒\n")
            f.write(f"文本: {result['texts']},\n 置信度: {result['confidence']:.4f}\n")
            f.write(f"ocr方法: {result['role']}\n")
            f.write("==============================================\n")
    print(f"文字识别完成，结果已保存至: {output_text_path}")

    # 将字幕保存为JSON文件
    json_output_path = f'{base_dir}{output_path.split(".")[0].split("/")[-1]}.json'
    with open(json_output_path, 'w', encoding='utf-8') as json_file:
        json.dump(text_results, json_file, ensure_ascii=False, indent=4)
    print(f"字幕已保存为JSON文件: {json_output_path}")

    return json_output_path



if __name__ == "__main__":
    video_path = "/data/hongzhili/shuchuan/guangdong/video_review/video_file/视频审核素材.mp4"
    output_path = clip_video(video_path=video_path)
    # 执行视频文字识别
    json_results_path = recognize_text_from_video(output_path)
    # 文本去重
    print("使用编辑距离方法分块去重:")
    text_result = []
    result_levenshtein = deduplicate_ocr_texts_by_blocks(json_results_path, method="levenshtein")


    # print(result_levenshtein)
    # if result_levenshtein:
    #     print(f"共找到 {len(result_levenshtein)} 个不同的文本块")
    #     for i, item in enumerate(result_levenshtein, 1):
    #         text_result.append(item['text'])
    # ocr_result = '，'.join(text_result)
    # asr_result = get_video_text(video_path)
    # final_result = model_worker_ds(ocr_result, asr_result)
    # print(f"最终结果：{final_result}")


    # print("\n使用模糊匹配方法分块去重:")
    # result_fuzzy = deduplicate_ocr_texts_by_blocks(json_results_path, method="fuzzy")
    # if result_fuzzy:
    #     print(f"共找到 {len(result_fuzzy)} 个不同的文本块")
    #     for i, item in enumerate(result_fuzzy, 1):
    #         print(f"{i}. {item['text']} (置信度: {item['confidence']:.4f}, 出现次数: {item['occurrences']})")




