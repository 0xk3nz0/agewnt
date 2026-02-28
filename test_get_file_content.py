from config import MAX_CHARS
from functions.get_files_info import get_file_content


lorem_content = get_file_content("calculator", "lorem.txt")
truncation_message = f'[...File "lorem.txt" truncated at {MAX_CHARS} characters]'

print("lorem_length=", len(lorem_content))
print("lorem_truncated=", lorem_content.endswith(truncation_message))

assert lorem_content.endswith(truncation_message)
assert len(lorem_content) == MAX_CHARS + len(truncation_message)

print(get_file_content("calculator", "main.py"))
print(get_file_content("calculator", "pkg/calculator.py"))
print(get_file_content("calculator", "/bin/cat"))
print(get_file_content("calculator", "pkg/does_not_exist.py"))
