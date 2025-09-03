import os
import shutil



# 删除文件夹下的所有内容
def clear_folder(folder_path):
    if os.path.exists(folder_path):
        for filename in os.listdir(folder_path):
            file_path = os.path.join(folder_path, filename)
            try:
                if os.path.isfile(file_path) or os.path.islink(file_path):
                    os.unlink(file_path)  # 删除文件或符号链接
                elif os.path.isdir(file_path):
                    shutil.rmtree(file_path)  # 删除子文件夹
            except Exception as e:
                print(f"无法删除 {file_path}。原因: {e}")
    else:
        print(f"文件夹 {folder_path} 不存在")

# 调用函数
# 指定文件夹路径
current_dir = os.path.dirname(os.path.abspath(__file__))
folder_paths = [f"{current_dir}/result",
                f"{current_dir}/output_frames",
                f"{current_dir}/video",
                f"{current_dir}/video_files",
                f"{current_dir}/video_file"]
for folder_path in folder_paths:
    clear_folder(folder_path)