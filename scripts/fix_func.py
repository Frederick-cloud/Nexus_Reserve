import re

with open("C:\\Users\\angel\\Desktop\\Gallery资产管理平台-v4-数据库版.html", "r", encoding="utf-8") as f:
    content = f.read()

# Find the old function
pos = content.find('function AddAssetPage')
endPos = content.find(',T4=[', pos)
oldFunc = content[pos:endPos]
print(f"Old function length: {len(oldFunc)}")

# Create the correct function - I'll write it more carefully by counting groups
# The structure is:
# return i.jsxs("div", {children:[
#   i.jsxs("div", {children:[back_btn, title_div]}),  // header - closes ]})
#   i.jsxs(ke, {children:[kt, Ee]})                    // card - closes ]})
# ]})                                                   // outermost - closes ]})
# }                                                     // function body

# Let me construct the proper ending
# Current ending: ...]})]})]})]})}
# Need:            ...],]})]})]})]})} 
# The header close ]}) is missing, and the separator , before card
# Also need outermost closing ]}) before function }

# Let me just find the last part of the function and fix it
# The tail after submit button should be:
# })}  - submit button close (close props, close i.jsx)
# ]    - close buttons children array 

# Actually, let me just look at the structure near the end
tail_marker = 'children:\"\\\\u6dfb\\\\u52a0\\\\u8d44\\\\u4ea7\"'
tail_start = content.find(tail_marker, pos)
if tail_start >= 0:
    tail = content[tail_start:endPos]
    print(f"Tail from submit string to end: {tail}")
    
    # The correct ending should be:
    # After the submit string, close submit i.jsx: })
    # Close buttons children: ]
    # Close buttons div: })
    # Close Ee: ]})
    # Close ke: ]})  
    # Close outermost: ]})
    # Close function: }
    # = })]})]})]})]})}

    # But we have: })]})]})]})}
    # Missing: ]}) before the final }
    
    # Let me fix by inserting ]}) before the last }
    old_tail = tail
    new_tail = re.sub(r'(\]})\)$', r']})]})', tail)  # Fix: add outermost level
    # Actually simpler - just find the imbalance and fix
    print(f"Tail ends with: {tail[-30:]}")
