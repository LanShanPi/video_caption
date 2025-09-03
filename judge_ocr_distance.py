import math
import copy
from loguru import logger

a = [
        [
            [
                [[1712.0, 15.0], [1933.0, 15.0], [1933.0, 51.0], [1712.0, 51.0]], ('校对无问题：0张', 0.9839967489242554)
                ], 
            [   
                [[964.0, 38.0], [1058.0, 38.0], [1058.0, 77.0], [964.0, 77.0]], ('已上传', 0.9994444251060486)
                ], 
            [   
                [[1246.0, 33.0], [1609.0, 39.0], [1606.0, 149.0], [1244.0, 143.0]], ('这些助理', 0.9992258548736572)
                ], 
            [
                [[2090.0, 41.0], [2359.0, 41.0], [2359.0, 74.0], [2090.0, 74.0]], ('2024-01-26 14:43:58', 0.9899055361747742)
                ],
            [
                [[2466.0, 41.0], [2672.0, 41.0], [2672.0, 77.0], [2466.0, 77.0]], ('查看结果删除', 0.9990758299827576)
                ], 
            [
                [[1715.0, 59.0], [1939.0, 59.0], [1939.0, 102.0], [1715.0, 102.0]], ('校对有问题：1张', 0.9986288547515869)
                ]
        ]
    ]

b = {
    'x_request_id': '6d1c64b3efc17060d4d990e61d392792',
    'code': 200, 
    'message': 'success', 
    'duration': 74, 
    'result': 
    {
        'pages': 
        [
            {'angle': 0, 
             'width': 2838, 
             'lines': [
                 {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.999, 
                  'position': [1713, 14, 1937, 14, 1937, 55, 1713, 55], 'text': '校对无问题：0张'}, 
                  {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.999, 
                   'position': [962, 36, 1061, 36, 1061, 78, 962, 78], 'text': '已上传'}, 
                   {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.999, 
                    'position': [2090, 42, 2359, 42, 2359, 72, 2090, 72], 'text': '2024-01-26 14:43:58'}, 
                    {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.985, 
                     'position': [2464, 36, 2677, 36, 2677, 78, 2464, 78], 'text': '查看结果 删除'}, 
                     {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.999, 
                      'position': [1713, 58, 1937, 58, 1937, 100, 1713, 100], 'text': '校对有问题：1张'}, 
                      {'angle': 0, 'type': 'text', 'direction': 1, 'handwritten': 0, 'score': 0.999, 
                       'position': [1250, 44, 1605, 44, 1605, 144, 1250, 144], 'text': '这些助理'}
                       ], 
                       'height': 164}]}, 
                       'version': 'v2.0.0'}


def get_rectangle_center(position):
    """
    计算给定四个点（长方形）的中心坐标
    :param position: list，格式为 [x1, y1, x2, y2, x3, y3, x4, y4]
    :return: tuple (center_x, center_y)
    """
    if len(position) != 8:
        raise ValueError("position 列表必须包含 8 个数，表示四个点的坐标")
    x_coords = position[0::2]  # 提取所有 x
    y_coords = position[1::2]  # 提取所有 y

    center_x = sum(x_coords) / 4
    center_y = sum(y_coords) / 4

    return center_x, center_y

def euclidean_distance(p1, p2):
    """
    计算两个点之间的欧几里得距离
    :param p1: tuple (x1, y1)
    :param p2: tuple (x2, y2)
    :return: float 距离
    """
    x1, y1 = p1
    x2, y2 = p2
    return math.sqrt((x2 - x1)**2 + (y2 - y1)**2)

def get_ocr_result(ocr_result,role,subtitle_area):
    logger.info("启用中心距离算法去除冗余字幕")
    if role == "paddleocr":
        result = copy.deepcopy(ocr_result)
        result[0] = []
        lines = copy.deepcopy(ocr_result[0])
        for i,line in enumerate(lines):
            # 计算识别出的文字的中心
            center_x, center_y = get_rectangle_center(line[0][0]+line[0][1]+line[0][2]+line[0][3])
            # 计算识别出的文字的中心到字幕区域中心的距离
            distance = euclidean_distance((center_x,center_y),(subtitle_area[0],subtitle_area[1]))
            lines[i].append(distance)
        # 计算距离最小的索引
        min_index = min(enumerate(lines), key=lambda x: x[1][-1])[0]
        result[0].append(ocr_result[0][min_index])
        return result

    else:
        result = copy.deepcopy(ocr_result)
        result["result"]["pages"][0]["lines"] = []
        lines = copy.deepcopy(ocr_result["result"]["pages"][0]["lines"])
        for i,line in enumerate(lines):
            # 计算识别出的文字的中心
            center_x, center_y = get_rectangle_center(line["position"])
            # 计算识别出的文字的中心到字幕区域中心的距离
            distance = euclidean_distance((center_x,center_y),(subtitle_area[0],subtitle_area[1]))
            lines[i]["distance"] = distance
        # 计算距离最小的索引
        min_index = min(enumerate(lines), key=lambda x: x[1]["distance"])[0]
        result["result"]["pages"][0]["lines"].append(ocr_result["result"]["pages"][0]["lines"][min_index])
        return result

# # 示例数据
# result = get_ocr_result(a,"paddleocr",[864, 875, 1000,60])
# print(result)