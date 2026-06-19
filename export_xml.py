import os
import xml.etree.ElementTree as ET
from xml.dom import minidom

def is_text_file(filepath):
    try:
        with open(filepath, 'tr', encoding='utf-8') as check_file:
            check_file.read(1024)
            return True
    except UnicodeDecodeError:
        return False
    except Exception:
        return False

project = ET.Element("project")
exclude_dirs = {'.git', 'node_modules', 'venv', '__pycache__', 'dist', 'build', '.github', 'tests'}
exclude_exts = {'.pyc', '.db', '.sqlite3', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.svg', '.webp'}

for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in exclude_dirs]
    for file in files:
        if any(file.endswith(ext) for ext in exclude_exts):
            continue
            
        filepath = os.path.join(root, file)
        if not is_text_file(filepath):
            continue
            
        rel_path = os.path.relpath(filepath, ".")
        if rel_path == "export_xml.py" or rel_path == "project_export.xml":
            continue
            
        file_elem = ET.SubElement(project, "file")
        file_elem.set("path", rel_path)
        content_elem = ET.SubElement(file_elem, "content")
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content_elem.text = f.read()
        except Exception as e:
            content_elem.text = f"Error reading file: {e}"

xml_str = ET.tostring(project, encoding='utf-8', method='xml')
parsed_xml = minidom.parseString(xml_str)
pretty_xml = parsed_xml.toprettyxml(indent="  ")

with open("project_export.xml", "w", encoding="utf-8") as f:
    f.write(pretty_xml)
print("Exported to project_export.xml")
