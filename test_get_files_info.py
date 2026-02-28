from functions.get_files_info import get_files_info



i = get_files_info("calculator", ".")
print(i)
i = get_files_info("calculator", "pkg")
print(i)
i = get_files_info("calculator", "/bin")
print(i)
i = get_files_info("calculator", "../")
print(i)