import os
import shutil
import subprocess

from google.genai import types
from pathlib import Path
from config import MAX_CHARS



schema_get_files_info = types.FunctionDeclaration(
    name="get_files_info",
    description="Lists files in a specified directory relative to the working directory, providing file size and directory status",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "directory": types.Schema(
                type=types.Type.STRING,
                description="Directory path to list files from, relative to the working directory (default is the working directory itself)",
            ),
        },
    ),
)

schema_get_file_content = types.FunctionDeclaration(
    name="get_file_content",
    description="Reads a file relative to the working directory and returns its contents (truncated when very large)",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="File path to read, relative to the working directory",
            ),
        },
        required=["file_path"],
    ),
)

schema_write_file = types.FunctionDeclaration(
    name="write_file",
    description="Writes content to a file path relative to the working directory, creating parent directories as needed",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="File path to write to, relative to the working directory",
            ),
            "content": types.Schema(
                type=types.Type.STRING,
                description="Text content to write into the file",
            ),
        },
        required=["file_path", "content"],
    ),
)

schema_run_python_file = types.FunctionDeclaration(
    name="run_python_file",
    description="Runs a Python file relative to the working directory with optional command-line arguments",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Python file path to execute, relative to the working directory",
            ),
            "args": types.Schema(
                type=types.Type.ARRAY,
                items=types.Schema(type=types.Type.STRING),
                description="Optional command-line arguments to pass to the Python file",
            ),
        },
        required=["file_path"],
    ),
)

def get_file_info(file: Path):
    return f"   - {file.name}: file_size={os.path.getsize(file)}, is_dir={file.is_dir()}"

def get_files_info(working_directory, directory="."):
    try:
        wd_abs = os.path.abspath(working_directory)
        target_dir = os.path.normpath(os.path.join(wd_abs, directory))

        # Will be True or False
        valid_target_dir = os.path.commonpath([wd_abs, target_dir]) == wd_abs
        if not valid_target_dir:
            return f'Error: Cannot list "{directory}" as it is outside the permitted working directory'
        if not Path(target_dir).is_dir():
            return f'Error: "{directory}" is not a directory'

        entries = [Path(target_dir) / name for name in os.listdir(target_dir)]
        return "\n".join(list(map(get_file_info, entries)))
    except Exception as e:
        return f"Error: {e}"


def get_file_content(working_directory, file_path):
    try:
        wd_abs = os.path.abspath(working_directory)
        target_file = os.path.normpath(os.path.join(wd_abs, file_path))

        valid_target_file = os.path.commonpath([wd_abs, target_file]) == wd_abs
        if not valid_target_file:
            return f'Error: Cannot read "{file_path}" as it is outside the permitted working directory'
        if not Path(target_file).is_file():
            return f'Error: File not found or is not a regular file: "{file_path}"'

        with open(target_file, "r") as f:
            content = f.read(MAX_CHARS)
            if f.read(1):
                content += f'[...File "{file_path}" truncated at {MAX_CHARS} characters]'
            return content
    except Exception as e:
        return f"Error: {e}"


def write_file(working_directory, file_path, content):
    try:
        wd_abs = os.path.abspath(working_directory)
        target_file = os.path.normpath(os.path.join(wd_abs, file_path))

        valid_target_file = os.path.commonpath([wd_abs, target_file]) == wd_abs
        if not valid_target_file:
            return f'Error: Cannot write to "{file_path}" as it is outside the permitted working directory'
        if os.path.isdir(target_file):
            return f'Error: Cannot write to "{file_path}" as it is a directory'

        os.makedirs(os.path.dirname(target_file), exist_ok=True)
        with open(target_file, "w") as f:
            f.write(content)

        return f'Successfully wrote to "{file_path}" ({len(content)} characters written)'
    except Exception as e:
        return f"Error: {e}"


def run_python_file(working_directory, file_path, args=None):
    try:
        wd_abs = os.path.abspath(working_directory)
        target_file = os.path.normpath(os.path.join(wd_abs, file_path))

        valid_target_file = os.path.commonpath([wd_abs, target_file]) == wd_abs
        if not valid_target_file:
            return f'Error: Cannot execute "{file_path}" as it is outside the permitted working directory'
        if not os.path.isfile(target_file):
            return f'Error: "{file_path}" does not exist or is not a regular file'
        if not target_file.endswith(".py"):
            return f'Error: "{file_path}" is not a Python file'

        command = ["python", target_file]
        if shutil.which("python") is None:
            command = ["python3", target_file]
        if args:
            command.extend(args)

        completed = subprocess.run(
            command,
            cwd=wd_abs,
            capture_output=True,
            text=True,
            timeout=30,
        )

        output_parts = []
        if completed.returncode != 0:
            output_parts.append(f"Process exited with code {completed.returncode}")
        if not completed.stdout and not completed.stderr:
            output_parts.append("No output produced")
        else:
            if completed.stdout:
                output_parts.append(f"STDOUT: {completed.stdout}")
            if completed.stderr:
                output_parts.append(f"STDERR: {completed.stderr}")

        return "\n".join(output_parts)
    except Exception as e:
        return f"Error: executing Python file: {e}"
