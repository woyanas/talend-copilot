import re

with open('frontend/style.css', 'r') as f:
    css = f.read()

# Simplify shadow
css = css.replace('--shadow:    0 4px 14px rgba(0,0,0,0.06);', '--shadow:    0 1px 2px rgba(0,0,0,0.05);')

# Badges (replace linear gradients with solid colors)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*var\(--accent\),\s*#8b5cf6\);', 'background: var(--accent);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#f59e0b,\s*#d97706\);', 'background: var(--warn);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#a855f7,\s*#7c3aed\);', 'background: var(--purple);', css)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*#22c55e,\s*#16a34a\);', 'background: var(--success);', css)

# Primary Button (remove gradient and large shadow)
css = re.sub(r'background:\s*linear-gradient\(135deg,\s*var\(--accent\),\s*#8b5cf6\);', 'background: var(--accent);', css)
css = re.sub(r'box-shadow:\s*0 4px 16px rgba\(99,102,241,0\.3\);', 'box-shadow: none;', css)
css = re.sub(r'transform:\s*translateY\(-1px\);\s*box-shadow:\s*0 6px 20px rgba\(99,102,241,0\.45\);', 'transform: none; box-shadow: none; opacity: 0.9;', css)

# Loading Bar
css = re.sub(r'background:\s*linear-gradient\(90deg,\s*var\(--accent\),\s*#8b5cf6,\s*var\(--accent\)\);', 'background: var(--accent);', css)

# Card Grid (remove hover box-shadow effect, just keep border color change if any)
css = re.sub(r'transition:\s*box-shadow var\(--transition\);', 'transition: border-color var(--transition);', css)
css = re.sub(r'box-shadow:\s*0 0 0 1px var\(--accent\);', 'border-color: var(--accent); box-shadow: none;', css)

# Command List / Raw Output / Evidence / History (make these less dark-themed/flashy, more standard flat light-theme blocks)
css = css.replace('background: #0a0c14; color: #67e8f9;', 'background: var(--bg-input); color: var(--text);')
css = css.replace('border: 1px solid rgba(103,232,249,0.2);', 'border: 1px solid var(--border);')

css = css.replace('background: rgba(0,0,0,0.3); color: #e2e8f0;', 'background: var(--bg-input); color: var(--text);')
css = css.replace('border: 1px solid rgba(168,85,247,0.2);', 'border: 1px solid var(--border);')

css = css.replace('background: rgba(0,0,0,0.2); border: 1px solid rgba(56,189,248,0.2);', 'background: var(--bg-input); border: 1px solid var(--border);')
css = css.replace('color: #fde68a;', 'color: var(--text);')
css = css.replace('color: #d4c07a;', 'color: var(--muted);')

css = css.replace('background: #0a0c14; color: #4ade80;', 'background: var(--bg-input); color: var(--text);')

# Textareas (remove the box shadow on focus)
css = css.replace('box-shadow: 0 0 0 3px rgba(99,102,241,0.15);', 'box-shadow: none;')

with open('frontend/style.css', 'w') as f:
    f.write(css)
