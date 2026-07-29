with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Strategy:
# 1. Remove the function declaration `function AddAssetPage(...){...}` that's before `const R4=`
# 2. Insert AddAssetPage as a const arrow function INSIDE the const chain, between T4 and D4
# 3. Keep the T4 and D4 modifications

# The arrow function body (same balanced logic, just different syntax)
arrow_body = r'''({go:n})=>{const{createAsset:Y}=va(),[G,H]=y.useState(""),[J,K]=y.useState(""),[Q,ee]=y.useState(""),[te,oe]=y.useState("B"),[le,re]=y.useState("1"),[ue,ce]=y.useState(""),[de,fe]=y.useState("\ud83d\udce6"),[pe,me]=y.useState(""),xe=()=>{if(!G.trim()||!J.trim()||!Q.trim())return void Ve.error("\u8bf7\u586b\u5199\u540d\u79f0\u3001\u7f16\u7801\u548c\u5206\u7c7b");Y({name:G.trim(),code:J.trim().toUpperCase(),category:Q.trim(),grade:te,totalQty:parseInt(le,10)||1,availQty:parseInt(le,10)||1,description:ue.trim()||void 0,image:de.trim()||void 0,warehouseLocation:pe.trim()||void 0,status:"available"});Ve.success("\u8d44\u4ea7\u6dfb\u52a0\u6210\u529f");H(""),K(""),ee(""),re("1"),oe("B"),ce(""),fe("\ud83d\udce6"),me(""),n("ap-home")};return i.jsxs("div",{"code-path":"src/pages/admin/AddAsset.tsx:1:5",className:"space-y-5 max-w-2xl",children:[i.jsxs("div",{className:"flex items-center gap-3",children:[i.jsx(we,{variant:"outline",size:"icon",onClick:()=>n("ap-home"),children:i.jsx(yx,{className:"w-4 h-4"})}),i.jsxs("div",{children:[i.jsx("h2",{className:"text-2xl font-bold text-slate-900",children:"\u589e\u52a0\u8d44\u4ea7"}),i.jsx("p",{className:"text-sm text-slate-500 mt-0.5",children:"\u6dfb\u52a0\u65b0\u8d44\u4ea7\u5230\u8d44\u4ea7\u76ee\u5f55"})]})]}),i.jsxs(ke,{className:"border-slate-200",children:[i.jsx(kt,{className:"pb-2",children:i.jsx(Et,{className:"text-base flex items-center gap-2",children:[i.jsx("span",{className:"w-4 h-4 text-indigo-500 flex items-center justify-center text-sm font-bold"},"+")," \u8d44\u4ea7\u4fe1\u606f"]})}),i.jsxs(Ee,{className:"space-y-3",children:[i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u540d\u79f0 *"}),i.jsx(Lt,{placeholder:"\u5982 Camera X-Pro 3",value:G,onChange:z=>H(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u7f16\u7801 *"}),i.jsx(Lt,{placeholder:"\u5982 QR-2001",value:J,onChange:z=>K(z.target.value.toUpperCase())})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u5206\u7c7b *"}),i.jsx(Lt,{placeholder:"\u5982 \u76f8\u673a",value:Q,onChange:z=>ee(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u7b49\u7ea7"}),i.jsx("select",{value:te,onChange:z=>oe(z.target.value),className:"flex h-9 w-full rounded-lg border border-slate-200 bg-white px-3 py-1 text-sm shadow-sm font-mono",children:[i.jsx("option",{value:"A",children:"A (\u9ad8\u4ef7\u503c)"}),i.jsx("option",{value:"B",children:"B (\u4e2d\u4ef7\u503c)"}),i.jsx("option",{value:"C",children:"C (\u4f4e\u4ef7\u503c)"})]})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u603b\u6570\u91cf *"}),i.jsx(Lt,{type:"number",min:"1",placeholder:"1",value:le,onChange:z=>re(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u56fe\u6807"}),i.jsx(Lt,{placeholder:"\u5982 \U0001f4f7",value:de,onChange:z=>fe(z.target.value)})]})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u63cf\u8ff0"}),i.jsx("textarea",{placeholder:"\u8d44\u4ea7\u63cf\u8ff0\uff08\u9009\u586b\uff09",value:ue,onChange:z=>ce(z.target.value),className:"flex min-h-[60px] w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-sm font-mono resize-y"})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u4ed3\u5e93\u4f4d\u7f6e"}),i.jsx(Lt,{placeholder:"\u5982 A-1",value:pe,onChange:z=>me(z.target.value)})]}),i.jsxs("div",{className:"flex gap-3 pt-4",children:[i.jsx(we,{variant:"outline",onClick:()=>n("ap-home"),children:"\u53d6\u6d88"}),i.jsx(we,{onClick:xe,children:"\u6dfb\u52a0\u8d44\u4ea7"})]})]})]})]})}'''

# Verify balance
print(f"Arrow body braces: open={arrow_body.count('{')} close={arrow_body.count('}')} , parens: open={arrow_body.count('(')} close={arrow_body.count(')')}")

# Step 1: Find and remove the function declaration before const R4=
func_start = content.find('function AddAssetPage({go:n})')
if func_start < 0:
    print("ERROR: function AddAssetPage not found!")
    exit(1)

# Find where the function body ends - after the closing } of the function
# The function declaration is `function AddAssetPage({go:n}){...}`
# We need to find the matching `}` of the function body
# The function body ends with `}]})}`
# Let's find it by looking 4302 chars ahead (the function length)
func_end = func_start + len('function AddAssetPage({go:n})') + len(arrow_body) - len('({go:n})=>')
# Arrow body starts with `({go:n})=>{...}` where `{go:n}` replaces `{go:n}` and `=>` is added
# Wait, arrow_body includes `({go:n})=>` in its length too
# Actually, let's just search for `}` followed by `const R4=`
# The function ends at the `}` that's followed by `const R4=`

# Simple approach: remove from func_start to the `}` just before `const R4=`
const_marker = 'const R4=[{key:"dashboard"'
const_pos = content.find(const_marker)
print(f"const R4 at: {const_pos}")
print(f"function AddAssetPage at: {func_start}")

# Verify there's no other function between them
between = content[func_start:const_pos]
print(f"Between func and const: {between[:50]}...{between[-50:]}")

# The function ends right before const_pos. But let me find the exact boundary.
# Look for `}` followed by `const` in this range
end_of_func = const_pos  # the function body ends here
# Trim trailing whitespace/newlines
while end_of_func > func_start and content[end_of_func-1] in ' \t\r\n}':
    end_of_func -= 1

# Actually, the function ends with `})}` + `const`. The `}` at const_pos-1 closes the function body.
# But I need to remove from func_start to const_pos
# After removal, content[func_start:] should start with 'const R4='
print(f"Content at boundary: {repr(content[const_pos-5:const_pos+10])}")

# Remove the function declaration
content_no_func = content[:func_start] + content[const_pos:]
print(f"Content after removal, {const_pos - func_start} chars removed")

# Now content_no_func has no function declaration.
# Verify
if 'function AddAssetPage' in content_no_func:
    print("ERROR: function still present!")
    # There might be another copy
    idx1 = content_no_func.find('function AddAssetPage')
    print(f"Remaining at: {idx1}")

# Step 2: Insert the const arrow function into the const chain, after T4 but before D4
# The const chain is: const R4=[...],T4=[{...}],D4={...},M4=[...]
# I need to add: AddAssetPage=({go:n})=>{...}, between T4 and D4

# Find the T4 closing bracket pattern and D4 opening
# Look for `}],D4=` which is T4's closing followed by D4
t4_close_marker = 'icon:_x}],D4={'
# Wait, in our modified file T4 now has `icon:k5}` as the last item
# Let me find what the T4 closing looks like
t4_end = content_no_func.find('}],D4={')
if t4_end < 0:
    print("ERROR: T4 end not found!")
    exit(1)

print(f"T4 end (}],D4=) at: {t4_end}")

# Insert AddAssetPage assignment right before D4
# We want: ...}],AddAssetPage=({go:n})=>{...},D4={...
insertion = f',AddAssetPage={arrow_body}'
new_content = content_no_func[:t4_end] + '}' + insertion + ',D4={' + content_no_func[t4_end+6:]  # skip `}],D4={`

# Wait, that's not right. Let me be more careful.
# The text is: ...}],D4={...
# I want:     ...}],AddAssetPage=...,D4={...
# So I replace `]` with `],AddAssetPage=...` and keep `,D4={`

pos = t4_end  # points to `}` of `}],D4={`
before = content_no_func[:pos]  # up to `}`
after = content_no_func[pos:]   # from `}],D4={...`
# Actually `}],D4={` at position t4_end starts with `}`
# The `]` immediately follows the T4 array
# I want: T4_array_close + `,AddAssetPage=({go:n})=>{...},` + `D4={...`
# So: ...T4 items}],AddAssetPage=...,D4=...

insert = f',AddAssetPage={arrow_body}'
new_content = content_no_func[:t4_end] + '}' + insert + ',D4={' + content_no_func[t4_end+6:]

# Check if D4 already has the ap-add-asset route and T4 has the menu item
if 'ap-add-asset' not in new_content:
    print("ERROR: ap-add-asset not found in T4!")
    # Add the menu item
    t4_item = ',{key:"ap-add-asset",label:"\u589e\u52a0\u8d44\u4ea7",icon:k5}'
    # Find T4's closing }
    # Find T4 in the const chain
    t4_start = new_content.find('T4=[{key:"ap-home"')
    if t4_start >= 0:
        # Find the closing }] of T4
        t4_items_end = new_content.find('}],D4={', t4_start)
        if t4_items_end >= 0:
            new_content = new_content[:t4_items_end] + '}' + t4_item + new_content[t4_items_end+1:]
            print("T4 item added")
            
    # Also add D4 route
    d4_route = ',"ap-add-asset":AddAssetPage'
    d4_marker = '"ap-return":E4}'
    d4_pos = new_content.find(d4_marker)
    if d4_pos >= 0:
        new_content = new_content[:d4_pos+14] + d4_route + new_content[d4_pos+14:]
        print("D4 route added")

# Verify balance in a window around the changes
# Check if AddAssetPage is in the file
if 'AddAssetPage' not in new_content:
    print("ERROR: AddAssetPage not in file!")

# Write file
with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'w', encoding='utf-8') as f:
    f.write(new_content)

print(f"\nDone! New size: {len(new_content)}")
print(f"Has function declaration: {'function AddAssetPage' in new_content}")
print(f"Has const AddAssetPage: {'AddAssetPage=(' in new_content}")
print(f"Has createAsset: {'createAsset:K' in new_content}")

# Check for id=root
print(f"Has id=root: {'id=\"root\"' in new_content}")
