# main.py

from importer import get_latest_files

SOURCE_FOLDER = r"C:\QA\extractor2-12"

files = get_latest_files(SOURCE_FOLDER)

for table_name, file_path in files.items():
    print(table_name)
    print(file_path)
    print()