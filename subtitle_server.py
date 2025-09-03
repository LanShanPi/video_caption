from fastapi import FastAPI
from pydantic import BaseModel
from typing import List
from my_work_v5 import get_subtitle

app = FastAPI()

class VideoRequest(BaseModel):
    video_url: str
    subtitle_area: List[int]

@app.post("/get_subtitle/")
async def get_subtitle_api(req: VideoRequest):
    """
    接收视频URL和字幕区域，返回去重后的字幕文本列表
    """
    # get_subtitle为同步函数，异步调用时建议放到线程池中
    import asyncio
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, get_subtitle, req.video_url, req.subtitle_area)
    return result

# 若需直接运行此服务，可添加如下代码
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
