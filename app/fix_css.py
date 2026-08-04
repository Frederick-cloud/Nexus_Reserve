import re

# Read the file
with open('index.html', 'r', encoding='utf-8') as f:
    text = f.read()

# Fix the malformed nexus-nav-selected block
# Remove the duplicate old properties that got left behind
pattern = r'(\.nexus-nav-selected \{[^}]+\})\s*\n\s*color: #fff;\s*\n\s*background: linear-gradient\(135deg, #111827, #312e81\);\s*\n\s*box-shadow: 0 10px 24px -14px rgba\(15, 23, 42, 0\.8\);\s*\n\s*\}'
replacement = r'\1'
text = re.sub(pattern, replacement, text)

# Also fix any other duplicate blocks in the PwC CSS section
pattern2 = r'(\.nexus-nav-selected\{[^}]+\})\s*\n\s*color: #fff;\s*\n\s*background: linear-gradient\(135deg, #111827, #312e81\);\s*\n\s*box-shadow: 0 10px 24px -14px rgba\(15, 23, 42, 0\.8\);\s*\n\s*\}'
text = re.sub(pattern2, replacement, text)

# Remove any standalone leftover color/background/box-shadow lines after nexus-nav-selected
lines = text.split('\n')
cleaned_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # Check if this is a leftover property line that shouldn't be here
    if i > 0 and 'nexus-nav-selected' in lines[i-1] and line.strip().startswith('color: #fff;'):
        # Skip this and the next two lines (background and box-shadow) and closing brace
        i += 1
        while i < len(lines) and not lines[i].strip().startswith('.nexus-nav-idle'):
            i += 1
        continue
    cleaned_lines.append(line)
    i += 1

text = '\n'.join(cleaned_lines)

# Write back
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(text)

print('Fixed index.html')
