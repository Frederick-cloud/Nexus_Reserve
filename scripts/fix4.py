# -*- coding: utf-8 -*-
with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Arrow function body (balanced verified)
arrow_body = r'''({go:n})=>{const{createAsset:Y}=va(),[G,H]=y.useState(""),[J,K]=y.useState(""),[Q,ee]=y.useState(""),[te,oe]=y.useState("B"),[le,re]=y.useState("1"),[ue,ce]=y.useState(""),[de,fe]=y.useState("\ud83d\udce6"),[pe,me]=y.useState(""),xe=()=>{if(!G.trim()||!J.trim()||!Q.trim())return void Ve.error("\u8bf7\u586b\u5199\u540d\u79f0\u3001\u7f16\u7801\u548c\u5206\u7c7b");Y({name:G.trim(),code:J.trim().toUpperCase(),category:Q.trim(),grade:te,totalQty:parseInt(le,10)||1,availQty:parseInt(le,10)||1,description:ue.trim()||void 0,image:de.trim()||void 0,warehouseLocation:pe.trim()||void 0,status:"available"});Ve.success("\u8d44\u4ea7\u6dfb\u52a0\u6210\u529f");H(""),K(""),ee(""),re("1"),oe("B"),ce(""),fe("\ud83d\udce6"),me(""),n("ap-home")};return i.jsxs("div",{"code-path":"src/pages/admin/AddAsset.tsx:1:5",className:"space-y-5 max-w-2xl",children:[i.jsxs("div",{className:"flex items-center gap-3",children:[i.jsx(we,{variant:"outline",size:"icon",onClick:()=>n("ap-home"),children:i.jsx(yx,{className:"w-4 h-4"})}),i.jsxs("div",{children:[i.jsx("h2",{className:"text-2xl font-bold text-slate-900",children:"\u589e\u52a0\u8d44\u4ea7"}),i.jsx("p",{className:"text-sm text-slate-500 mt-0.5",children:"\u6dfb\u52a0\u65b0\u8d44\u4ea7\u5230\u8d44\u4ea7\u76ee\u5f55"})]})]}),i.jsxs(ke,{className:"border-slate-200",children:[i.jsx(kt,{className:"pb-2",children:i.jsx(Et,{className:"text-base flex items-center gap-2",children:[i.jsx("span",{className:"w-4 h-4 text-indigo-500 flex items-center justify-center text-sm font-bold"},"+")," \u8d44\u4ea7\u4fe1\u606f"]})}),i.jsxs(Ee,{className:"space-y-3",children:[i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u540d\u79f0 *"}),i.jsx(Lt,{placeholder:"\u5982 Camera X-Pro 3",value:G,onChange:z=>H(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u7f16\u7801 *"}),i.jsx(Lt,{placeholder:"\u5982 QR-2001",value:J,onChange:z=>K(z.target.value.toUpperCase())})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u5206\u7c7b *"}),i.jsx(Lt,{placeholder:"\u5982 \u76f8\u673a",value:Q,onChange:z=>ee(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u7b49\u7ea7"}),i.jsx("select",{value:te,onChange:z=>oe(z.target.value),className:"flex h-9 w-full rounded-lg border border-slate-200 bg-white px-3 py-1 text-sm shadow-sm font-mono",children:[i.jsx("option",{value:"A",children:"A (\u9ad8\u4ef7\u503c)"}),i.jsx("option",{value:"B",children:"B (\u4e2d\u4ef7\u503c)"}),i.jsx("option",{value:"C",children:"C (\u4f4e\u4ef7\u503c)"})]})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u603b\u6570\u91cf *"}),i.jsx(Lt,{type:"number",min:"1",placeholder:"1",value:le,onChange:z=>re(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u56fe\u6807"}),i.jsx(Lt,{placeholder:"\u5982 \U0001f4f7",value:de,onChange:z=>fe(z.target.value)})]})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u63cf\u8ff0"}),i.jsx("textarea",{placeholder:"\u8d44\u4ea7\u63cf\u8ff0\uff08\u9009\u586b\uff09",value:ue,onChange:z=>ce(z.target.value),className:"flex min-h-[60px] w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-sm font-mono resize-y"})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u4ed3\u5e93\u4f4d\u7f6e"}),i.jsx(Lt,{placeholder:"\u5982 A-1",value:pe,onChange:z=>me(z.target.value)})]}),i.jsxs("div",{className:"flex gap-3 pt-4",children:[i.jsx(we,{variant:"outline",onClick:()=>n("ap-home"),children:"\u53d6\u6d88"}),i.jsx(we,{onClick:xe,children:"\u6dfb\u52a0\u8d44\u4ea7"})]})]})]})]})}'''

b = arrow_body.count('{') - arrow_body.count('}')
p = arrow_body.count('(') - arrow_body.count(')')
print(f"Arrow balance: braces={b} parens={p}")
assert b == 0 and p == 0

# Step 1: Remove function declaration before const R4=
func_start = content.find('function AddAssetPage({go:n})')
if func_start < 0:
    print("ERROR: function AddAssetPage not found!")
    exit(1)

const_marker = 'const R4=[{key:"dashboard"'
const_pos = content.find(const_marker)
print(f"func at {func_start}, const at {const_pos}")

# Remove everything from func_start to const_pos
content = content[:func_start] + content[const_pos:]

# Verify no function declaration
assert 'function AddAssetPage' not in content, "Function still present!"
print("Function declaration removed.")

# Step 2: Add AddAssetPage as const inside the chain, between T4 and D4
# Find T4 closing followed by D4
t4_end = content.find('}],D4={')
print(f"T4 end at: {t4_end}")

if t4_end < 0:
    print("ERROR: can't find T4/D4 boundary!")
    exit(1)

# Insert AddAssetPage between T4's ] and ,D4={
# text is: ...}],D4={...
# Want:    ...}],AddAssetPage=...,D4={...
insert_pos = t4_end + 2  # after `]` but before `,`
insert_text = f',AddAssetPage={arrow_body}'
content = content[:insert_pos] + insert_text + content[insert_pos:]

# Step 3: Add menu item to T4 if not present
if 'ap-add-asset' not in content:
    t4_item = ',{key:"ap-add-asset",label:"\u589e\u52a0\u8d44\u4ea7",icon:k5}'
    # Find the last item in T4 before ]],
    # Actually T4 items end with `}],` before D4
    # But we've inserted AddAssetPage= between, so now:
    # T4 ends with `}],AddAssetPage=...,D4={`
    # We need to insert before the `]`
    # Find T4 section: `T4=[{key:"ap-home"...`
    t4_start = content.find('T4=[{key:"ap-home"')
    # Find the `]` that closes T4 array
    # After the last item, we have `}],AddAssetPage=`.
    # So the `]` is at: (position of `}],AddAssetPage=`) + 1
    # Find `],AddAssetPage=` 
    boundary = content.find('],AddAssetPage=')
    if boundary >= 0:
        content = content[:boundary] + t4_item + content[boundary:]
        print("T4 item added")

# Step 4: Add D4 route
d4_route = ',"ap-add-asset":AddAssetPage'
d4_marker = '"ap-return":E4}'
d4_pos = content.find(d4_marker)
if d4_pos >= 0:
    content = content[:d4_pos+14] + d4_route + content[d4_pos+14:]
    print("D4 route added")

# Verify createAsset
if 'createAsset:K' not in content:
    print("WARNING: createAsset not found - may need to re-add")

# Write
with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'w', encoding='utf-8') as f:
    f.write(content)

print(f"\nDone! Size: {len(content)}")
print(f"Has const AddAssetPage: {'AddAssetPage=(' in content}")
print(f"Has ap-add-asset in T4: {'ap-add-asset' in content}")
print(f"Has D4 route: {'ap-add-asset\":AddAssetPage' in content}")
print(f"Has createAsset: {'createAsset:K' in content}")
print(f"Has id=root: {'id=\"root\"' in content}")
