import re

with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'r', encoding='utf-8') as f:
    content = f.read()

# The balanced function (same as before)
fbody = r'''function AddAssetPage({go:n}){const{createAsset:Y}=va(),[G,H]=y.useState(""),[J,K]=y.useState(""),[Q,ee]=y.useState(""),[te,oe]=y.useState("B"),[le,re]=y.useState("1"),[ue,ce]=y.useState(""),[de,fe]=y.useState("\ud83d\udce6"),[pe,me]=y.useState(""),xe=()=>{if(!G.trim()||!J.trim()||!Q.trim())return void Ve.error("\u8bf7\u586b\u5199\u540d\u79f0\u3001\u7f16\u7801\u548c\u5206\u7c7b");Y({name:G.trim(),code:J.trim().toUpperCase(),category:Q.trim(),grade:te,totalQty:parseInt(le,10)||1,availQty:parseInt(le,10)||1,description:ue.trim()||void 0,image:de.trim()||void 0,warehouseLocation:pe.trim()||void 0,status:"available"});Ve.success("\u8d44\u4ea7\u6dfb\u52a0\u6210\u529f");H(""),K(""),ee(""),re("1"),oe("B"),ce(""),fe("\ud83d\udce6"),me(""),n("ap-home")};return i.jsxs("div",{"code-path":"src/pages/admin/AddAsset.tsx:1:5",className:"space-y-5 max-w-2xl",children:[i.jsxs("div",{className:"flex items-center gap-3",children:[i.jsx(we,{variant:"outline",size:"icon",onClick:()=>n("ap-home"),children:i.jsx(yx,{className:"w-4 h-4"})}),i.jsxs("div",{children:[i.jsx("h2",{className:"text-2xl font-bold text-slate-900",children:"\u589e\u52a0\u8d44\u4ea7"}),i.jsx("p",{className:"text-sm text-slate-500 mt-0.5",children:"\u6dfb\u52a0\u65b0\u8d44\u4ea7\u5230\u8d44\u4ea7\u76ee\u5f55"})]})]}),i.jsxs(ke,{className:"border-slate-200",children:[i.jsx(kt,{className:"pb-2",children:i.jsx(Et,{className:"text-base flex items-center gap-2",children:[i.jsx("span",{className:"w-4 h-4 text-indigo-500 flex items-center justify-center text-sm font-bold"},"+")," \u8d44\u4ea7\u4fe1\u606f"]})}),i.jsxs(Ee,{className:"space-y-3",children:[i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u540d\u79f0 *"}),i.jsx(Lt,{placeholder:"\u5982 Camera X-Pro 3",value:G,onChange:z=>H(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u8d44\u4ea7\u7f16\u7801 *"}),i.jsx(Lt,{placeholder:"\u5982 QR-2001",value:J,onChange:z=>K(z.target.value.toUpperCase())})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u5206\u7c7b *"}),i.jsx(Lt,{placeholder:"\u5982 \u76f8\u673a",value:Q,onChange:z=>ee(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u7b49\u7ea7"}),i.jsx("select",{value:te,onChange:z=>oe(z.target.value),className:"flex h-9 w-full rounded-lg border border-slate-200 bg-white px-3 py-1 text-sm shadow-sm font-mono",children:[i.jsx("option",{value:"A",children:"A (\u9ad8\u4ef7\u503c)"}),i.jsx("option",{value:"B",children:"B (\u4e2d\u4ef7\u503c)"}),i.jsx("option",{value:"C",children:"C (\u4f4e\u4ef7\u503c)"})]})]})]}),i.jsxs("div",{className:"grid grid-cols-2 gap-3",children:[i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u603b\u6570\u91cf *"}),i.jsx(Lt,{type:"number",min:"1",placeholder:"1",value:le,onChange:z=>re(z.target.value)})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u56fe\u6807"}),i.jsx(Lt,{placeholder:"\u5982 \U0001f4f7",value:de,onChange:z=>fe(z.target.value)})]})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u63cf\u8ff0"}),i.jsx("textarea",{placeholder:"\u8d44\u4ea7\u63cf\u8ff0\uff08\u9009\u586b\uff09",value:ue,onChange:z=>ce(z.target.value),className:"flex min-h-[60px] w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-sm font-mono resize-y"})]}),i.jsxs("div",{className:"space-y-1.5",children:[i.jsx("label",{className:"text-sm font-medium text-slate-700",children:"\u4ed3\u5e93\u4f4d\u7f6e"}),i.jsx(Lt,{placeholder:"\u5982 A-1",value:pe,onChange:z=>me(z.target.value)})]}),i.jsxs("div",{className:"flex gap-3 pt-4",children:[i.jsx(we,{variant:"outline",onClick:()=>n("ap-home"),children:"\u53d6\u6d88"}),i.jsx(we,{onClick:xe,children:"\u6dfb\u52a0\u8d44\u4ea7"})]})]})]})]})}'''

# Verify balance
opens = fbody.count('{')
closes = fbody.count('}')
p_opens = fbody.count('(')
p_closes = fbody.count(')')
print(f"Balance: braces={opens-closes}, parens={p_opens-p_closes}")
assert opens == closes and p_opens == p_closes, "Imbalanced!"

# Strategy: Find the insertion point before 'const R4=' 
# and place the function declaration there as a separate statement.
# The function body ends with '}', so function AddAssetPage(){...}
# is a complete function declaration. Then 'const' starts a new const declaration.

const_marker = 'const R4=[{key:"dashboard"'
idx = content.find(const_marker)
print(f"const R4 at: {idx}")

# What's before const? Verify it's the right spot
before_const = content[idx-20:idx]
print(f"Before const: {before_const!r}")

# Insert function before const, without comma
# Original: ...}]})}const R4=...
# New:      ...}]})}function AddAssetPage(...){...}const R4=...
new_content = content[:idx] + fbody + content[idx:]

# Now add T4 item and D4 route (same as before)
add_asset_item = ',{key:"ap-add-asset",label:"\u589e\u52a0\u8d44\u4ea7",icon:k5}'
t4_marker = 'icon:_x}],D4={'
t4_pos = new_content.find(t4_marker)
if t4_pos >= 0:
    new_content = new_content[:t4_pos+8] + add_asset_item + new_content[t4_pos+8:]
    print("T4 item added")

d4_marker = '"ap-return":E4}'
d4_pos = new_content.find(d4_marker)
if d4_pos >= 0:
    add_route = ',"ap-add-asset":AddAssetPage'
    new_content = new_content[:d4_pos+14] + add_route + new_content[d4_pos+14:]
    print("D4 route added")

# Also need to verify that the createAsset edit from earlier is intact
# If it's not in the file, re-add it
if 'createAsset:K' not in new_content:
    # Add createAsset to the context
    ca_marker = 'currentBooking:null}'
    ca_pos = new_content.find(ca_marker)
    if ca_pos >= 0:
        ca_add = ',createAsset:K=>{o(L=>({...L,assets:[...L.assets,{...K,id:fi("a"),kitId:void 0}]}))}'
        new_content = new_content[:ca_pos+18] + ca_add + new_content[ca_pos+18:]
        print("createAsset re-added")

with open(r'C:\Users\angel\Desktop\Gallery资产管理平台-v4-数据库版.html', 'w', encoding='utf-8') as f:
    f.write(new_content)

print(f"\nDone! New size: {len(new_content)}")
print(f"Has AddAssetPage: {'AddAssetPage' in new_content}")
print(f"Has ap-add-asset in T4: {'ap-add-asset' in new_content}")
print(f"Has createAsset: {'createAsset:K' in new_content}")
print(f"Has id=root: {'id=\"root\"' in new_content}")
