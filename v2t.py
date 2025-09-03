import subprocess
import os
import requests
import uuid
import dashscope
import json
from loguru import logger

current_dir = os.path.dirname(os.path.abspath(__file__))
video_path = os.path.join(current_dir, "video")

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

def get_audio_url(audio_path):

    # 定义URL
    url = "http://weixin.5rs.me/raysserve/v1.0/readArticle/obsUpload"

    # 定义文件和字符串参数
    files = {
        'file': (f'demo.mp3', open(audio_path, 'rb'), 'vioce/mp3')  # 假设文件类型为image/jpeg
    }
    data = { }
    # 发送POST请求
    response = requests.post(url, files=files, data=data)
    # 关闭文件对象
    files['file'][1].close()
    return response.json()['data']['url']

def get_audio(video_url):
    download_path = ""
    if not os.path.exists(video_url):
        # 如果不是本地视频文件，则下载视频
        # 下载视频文件
        video_response = requests.get(video_url)
        download_path = os.path.join(video_path, f"{str(uuid.uuid4())}.mp4")
        # 检查请求是否成功
        if video_response.status_code == 200:
            # 将内容写入文件
            with open(download_path, 'wb') as file:
                file.write(video_response.content)
            logger.info(f"视频已成功下载并保存到: {download_path}")
        else:
            logger.info(f"下载失败，状态码: {video_response.status_code}")

    final_path = video_url if os.path.exists(video_url) else download_path
    output_path = os.path.join("/".join(final_path.split("/")[:-1]), "video.mp3")
    # 构建 ffmpeg 命令
    command = [
        "ffmpeg",
        "-v", "quiet",  # 静默模式
        "-i", final_path,  # 输入视频文件
        "-q:a", "0",       # 保持音频质量
        "-map", "a",       # 仅提取音频流
        output_path        # 输出音频文件
    ]
    # 执行命令
    try:
        subprocess.run(command, check=True)
        logger.info(f"音频已成功提取到: {output_path}")
    except subprocess.CalledProcessError as e:
        logger.info(f"提取音频失败: {e}")

    # 将mp3文件上传到阿里云
    audio_url = get_audio_url(output_path)

    return output_path,audio_url

def ali_asr(audio_path,audio_url):
    # 这里是调用阿里云的语音识别接口
    dashscope.api_key='sk-bec09240a12a4d02a4b11fdb71966411'

    task_response=dashscope.audio.asr.Transcription.async_call(
        model='paraformer-v2',
        file_urls=[audio_url],
        language_hints=['zh', 'en', 'ja', 'yue', 'ko', 'de', 'fr', 'ru'],  # 语言提示
        )
    transcribe_response=dashscope.audio.asr.Transcription.wait(task=task_response.output.task_id)
    result_json = json.dumps(transcribe_response.output, indent=4, ensure_ascii=False)
    result_json = json.loads(result_json)
    try:
        response = requests.get(result_json["results"][0]["transcription_url"])
    except:
        return "ASR 失败，请检查视频文件是否存在或格式是否正确"

    # 定义保存路径
    save_path = os.path.join(f"{'/'.join(audio_path.split('/')[:-1])}/", "ori_asr.json")
    # 检查请求是否成功
    if response.status_code == 200:
        # 将内容写入文件
        with open(save_path, 'wb') as file:
            file.write(response.content)
        logger.info(f"asr结果的JSON 文件已成功下载并保存到: {save_path}")
    else:
        logger.info(f"下载失败，状态码: {response.status_code}")
    
    with open(save_path, 'r', encoding='utf-8') as file:
        data = json.load(file)
        # 抽取完整文本
        text = data["transcripts"][0]["text"]
        # 抽取每句话并生成新的json文件
        asr_json = []
        sentences = data["transcripts"][0]["sentences"]
        for i in range(len(sentences)):
            asr_json.append({"text":sentences[i]["text"],"timestamp":(sentences[i]["begin_time"]+sentences[i]["end_time"])/2000})
        logger.info("ASR 文本块抽取完成，生成公网可访问链接。")
        asr_result_save_path = os.path.join(f"{'/'.join(audio_path.split('/')[:-1])}/", "asr_result.json")
        with open(asr_result_save_path, "w", encoding="utf-8") as f:
            json.dump(asr_json, f, ensure_ascii=False, indent=4)
        asr_url = upload_files(asr_result_save_path)
        logger.info(f"ASR 结果公网链接:{asr_url}")
    return text,asr_url

def get_video_text(video_url):
    logger.info(f"启用ASR进行语音识别")
    audio_path,audio_url = get_audio(video_url)
    text,asr_url = ali_asr(audio_path,audio_url)
    return text,asr_url

# print(get_video_text("/data/hongzhili/shuchuan/guangdong/caption_extraction/video_files/81e0a063-5dac-4a43-83f7-55326fb2bf9f/video.mp4"))