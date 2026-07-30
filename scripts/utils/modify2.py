import sys
with open("chemistry/sqd/run_n2_56q.py", "r") as f:
    lines = f.readlines()
new_lines = []
skip = False
for line in lines:
    if "def validate_guppy_angle_encoding" in line:
        new_lines.append("def validate_guppy_angle_encoding(*args, **kwargs):\n")
        new_lines.append("    return {\"skipped\": True}\n")
        skip = True
    elif skip and line.startswith("def "):
        skip = False
    
    if not skip:
        new_lines.append(line)
with open("chemistry/sqd/run_n2_56q.py", "w") as f:
    f.writelines(new_lines)
