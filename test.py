# import json
# import Levenshtein

# def deduplicate_ocr_texts(json_file_path, threshold=2):
#     """
#     使用编辑距离去重 OCR 文本。

#     Args:
#         json_file_path (str): JSON 文件路径。
#         threshold (int): 编辑距离阈值。

#     Returns:
#         list: 去重后的文本列表。
#     """
#     unique_texts = []
#     try:
#         with open(json_file_path, 'r', encoding='utf-8') as f:
#             data = json.load(f)
#             for item in data:
#                 text = item.get('text')
#                 if text:
#                     is_duplicate = False
#                     for unique_text in unique_texts:
#                         distance = Levenshtein.distance(text, unique_text)
#                         if distance <= threshold:
#                             is_duplicate = True
#                             break
#                     if not is_duplicate:
#                         unique_texts.append(text)
#         return unique_texts
#     except FileNotFoundError:
#         print(f"错误：文件未找到：{json_file_path}")
#         return None
#     except json.JSONDecodeError:
#         print(f"错误：无法解码 JSON 文件：{json_file_path}")
#         return None
#     except Exception as e:
#         print(f"发生错误：{e}")
#         return None

# import json
# from fuzzywuzzy import fuzz

# def deduplicate_ocr_texts_fuzzy(json_file_path, threshold=90):
#     """
#     使用模糊匹配去重 OCR 文本。

#     Args:
#         json_file_path (str): JSON 文件路径。
#         threshold (int): 相似度阈值。

#     Returns:
#         list: 去重后的文本列表。
#     """
#     unique_texts = []
#     try:
#         with open(json_file_path, 'r', encoding='utf-8') as f:
#             data = json.load(f)
#             for item in data:
#                 text = item.get('text')
#                 if text:
#                     is_duplicate = False
#                     for unique_text in unique_texts:
#                         similarity = fuzz.ratio(text, unique_text)
#                         if similarity >= threshold:
#                             is_duplicate = True
#                             break
#                     if not is_duplicate:
#                         unique_texts.append(text)
#         return unique_texts
#     except FileNotFoundError:
#         print(f"错误：文件未找到：{json_file_path}")
#         return None
#     except json.JSONDecodeError:
#         print(f"错误：无法解码 JSON 文件：{json_file_path}")
#         return None
#     except Exception as e:
#         print(f"发生错误：{e}")
#         return None


# # 示例用法
# json_file_path = '/data/hongzhili/shuchuan/guangdong/video_review/result/5497cadd-1eaa-4b18-a6d8-1866dd73cb32.json'


# # unique_texts = deduplicate_ocr_texts(json_file_path)
# unique_texts = deduplicate_ocr_texts_fuzzy(json_file_path)
# if unique_texts:
#     print(unique_texts)



a = "123456"
b = "1234"
c = a in b or b in a
print(c)