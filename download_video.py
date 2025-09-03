import requests
import os
import uuid
from loguru import logger


def download_files(video_url):
    # 当前文件路径
    current_dir = os.path.dirname(os.path.abspath(__file__))
    video_files_dir = os.path.join(current_dir, "video_files")
    # 创建目录
    if not os.path.exists(video_files_dir):
        os.makedirs(video_files_dir)
    # 视频文件的保存路径
    video_uuid = str(uuid.uuid4())
    project_dir = os.path.join(video_files_dir,video_uuid)
    if not os.path.exists(project_dir):
        os.makedirs(project_dir)

    # 下载视频文件
    video_save_path = os.path.join(project_dir, "video"+f'.{video_url.split("/")[-1].split(".")[-1]}')
    # 发送GET请求下载视频
    voice_response = requests.get(video_url)
    # 检查请求是否成功
    if voice_response.status_code == 200:
        # 将内容写入文件
        with open(video_save_path, 'wb') as file:
            file.write(voice_response.content)
        logger.info(f"原始视频已成功下载并保存到: {video_save_path}")
    else:
        logger.error(f"原始视频下载失败，状态码: {voice_response.status_code}")
    
    # 返回是视频文件的保存路径
    return video_save_path


