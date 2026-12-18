import os

path = r"CoopSyncAI\backend\main.py"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

helper = '''
def get_workspace_root() -> str:
    env_root = os.getenv("STORAGE_ROOT")
    if env_root:
        os.makedirs(env_root, exist_ok=True)
        return os.path.abspath(env_root)
    return os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

def get_data_dir() -> str:
    env_data = os.getenv("DATA_DIR")
    if env_data:
        os.makedirs(env_data, exist_ok=True)
        return os.path.abspath(env_data)
    d = os.path.join(get_workspace_root(), "data")
    os.makedirs(d, exist_ok=True)
    return d
'''

anchor = "from auth.permissions import require_role, require_any_role, verify_ownership_or_roles\n"
assert anchor in text, "anchor not found"
text = text.replace(anchor, anchor + helper, 1)

old_ws = 'os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))'
text = text.replace(old_ws, "get_workspace_root()")

old_csv = '''    students_csv = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 "..", "students.csv")
    students_csv = os.path.normpath(students_csv)'''
text = text.replace(old_csv, '    students_csv = os.path.join(get_workspace_root(), "students.csv")')

old_ds = '''    dataset_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "..", "dataset", sid)
    dataset_dir = os.path.normpath(dataset_dir)'''
text = text.replace(old_ds, '    dataset_dir = os.path.join(get_workspace_root(), "dataset", sid)')

text = text.replace('data_dir = os.path.join(workspace_root, "data")', "data_dir = get_data_dir()")
text = text.replace('os.path.join(workspace_root, "data", "labels.csv")', 'os.path.join(get_data_dir(), "labels.csv")')
text = text.replace('os.path.join(workspace_root, "data", "haarcascade_frontalface_default.xml")', 'os.path.join(get_data_dir(), "haarcascade_frontalface_default.xml")')

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated main.py path helpers successfully")
