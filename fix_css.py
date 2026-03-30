import re

with open('frontend/style.css', 'r') as f:
    css = f.read()

# Make shadows subtler
css = re.sub(r'--shadow:\s*0 4px 14px rgba\(0,0,0,0\.06\);', '--shadow: 0 1px 3px rgba(0,0,0,0.05);', css)

# Make badges flat
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*var\(--accent\),\s*#8b5cf6\);', 'background: var(--accent);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#f59e0b,\s*#d97706\);', 'background: var(--warn);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#a855f7,\s*#7c3aed\);', 'background: var(--purple);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#22c55e,\s*#16a34a\);', 'background: var(--success);', css)

# Flat Buttons
css = re.sub(r'box-shadow:\s*0 4px 16px rgba\(99,102,241,0\.3\);', 'box-shadow: none;', css)
css = re.sub(r'transform:\s*translateY\(-1px\);\s*box-shadow:\s*0 6px 20px rgba\(99,102,241,0\.45\);', 'transform: none; box-shadow: none; opacity: 0.9;', css)

# Flat loading bar
css = re.sub(r'background:\s*linear-gradient\(90deg,\s*var\(--accent\),\s*#8b5cf6,\s*var\(--accent\)\);', 'background: var(--accent);', css)

# Simplify Cards
css = re.sub(r'transition:\s*box-shadow var\(--transition\);', 'transition: border-color var(--transition);', css)
css = re.sub(r'box-shadow:\s*0 0 0 1px var\(--accent\);', 'border-color: var(--accent); box-shadow: none;', css)

# Fix dark backgrounds on elements inside white panels to be flat and match the panel
css = re.sub(r'background:\s*#0a0c14;\s*color:\s*#67e8f9;', 'background: var(--bg-input); color: var(--text);', css)
css = re.sub(r'border:\s*1px solid rgba\(103,232,249,0\.2\);', 'border: 1px solid var(--border);', css)

css = re.sub(r'background:\s*rgba\(0,0,0,0\.3\);\s*color:\s*#e2e8f0;', 'background: var(--bg-input); color: var(--text);', css)
css = re.sub(r'border:\s*1px solid rgba\(168,85,247,0\.2\);', 'border: 1px solid var(--border);', css)

css = re.sub(r'background:\s*rgba\(0,0,0,0\.2\);\s*border:\s*1px solid rgba\(56,189,248,0\.2\);', 'background: var(--bg-input); border: 1px solid var(--border);', css)
css = re.sub(r'color:\s*#fde68a;', 'color: var(--text);', css)
css = re.sub(r'color:\s*#d4c07a;', 'color: var(--muted);', css)

css = re.sub(r'background:\s*#0a0c14;\s*color:\s*#4ade80;', 'background: var(--bg-input); color: var(--text);', css)

# Focus outlines flat
css = re.sub(r'box-shadow:\s*0 0 0 3px rgba\(99,102,241,0\.15\);', 'box-shadow: none;', css)
css = re.sub(r'box-shadow:\s*0 0 0 2px rgba\(14,165,233,\s*0\.15\);', 'box-shadow: none;', css)

# Textarea borders
css = re.sub(r'transition:\s*border-color var\(--transition\),\s*box-shadow var\(--transition\);', 'transition: border-color var(--transition);', css)

with open('frontend/style.css', 'w') as f:
    f.write(css)
