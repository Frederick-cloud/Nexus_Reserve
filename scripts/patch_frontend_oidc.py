#!/usr/bin/env python3
"""幂等地将 Nexus 编译前端切换为 OIDC Cookie/BFF 会话。"""

from __future__ import annotations

import re
import sys
from pathlib import Path


AUTH_PAGE = r'''function AuthPage(){return i.jsx("div",{className:"nexus-auth-shell min-h-screen bg-[#f3f5f9] flex items-center justify-center",children:i.jsxs("div",{className:"nexus-auth-card bg-white rounded-2xl shadow-xl p-10 text-center max-w-md",children:[i.jsx("h1",{className:"text-2xl font-bold text-slate-900",children:"Nexus Reserve"}),i.jsx("p",{className:"text-sm text-slate-500 mt-3",children:"账号、密码和角色由统一账号与权限中心管理。"}),i.jsx("a",{href:"/api/auth/login",className:"inline-flex mt-6 rounded-xl bg-orange-600 px-5 py-3 text-white font-semibold",children:"使用统一账号登录"})]})})}function _4'''


def patch(path: Path) -> None:
    text = path.read_text("utf-8")
    original = text
    text, count = re.subn(
        r"function AuthPage\(\{onAuthenticated\}\).*?function _4",
        AUTH_PAGE,
        text,
        count=1,
        flags=re.S,
    )
    if count == 0 and "使用统一账号登录" not in text:
        raise RuntimeError(f"{path}: 未找到 AuthPage")

    text, count = re.subn(
        r'function NS_TOKEN\(\)\{.*?\}function NS_FETCH\(u,o\)\{.*?return fetch\(u,o\)\}',
        'function NS_TOKEN(){return""}function NS_FETCH(u,o){return fetch(u,o)}',
        text,
        count=1,
        flags=re.S,
    )
    if count == 0 and 'function NS_TOKEN(){return""}' not in text:
        raise RuntimeError(f"{path}: 未找到 NS_FETCH")

    text = re.sub(
        r'if\(data\.token&&!NS_TOKEN\(\)\)sessionStorage\.setItem\("nexus-tab-token",data\.token\);?',
        "",
        text,
    )
    text = re.sub(r'sessionStorage\.removeItem\("nexus-tab-token"\)[,;]?', "", text)
    text = text.replace(
        'const logout=async()=>{try{await NS_FETCH("/api/auth/logout",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})}finally{setSessionUser(null)}}',
        'const logout=async()=>{try{const response=await NS_FETCH("/api/auth/logout",{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"}),data=await response.json();window.location=data.logoutUrl||"/"}finally{setSessionUser(null)}}',
    )
    text = text.replace(
        'sessionUser.role==="approver"',
        '(sessionUser.role==="pmo"||sessionUser.role==="super")',
    )
    text = text.replace(
        'u.role==="approver"?"审批人":"访客"',
        'u.role==="super"?"Super":u.role==="pmo"?"PMO":"用户"',
    )
    text = text.replace(
        'sessionUser.role==="approver"?"审批管理员":"借用人"',
        'sessionUser.role==="super"?"Super":sessionUser.role==="pmo"?"PMO":"用户"',
    )
    if "approverCode" in text or re.search(r'(?:Borrower|Approver)\d{4}!', text):
        raise RuntimeError(f"{path}: 仍包含已停用凭据或注册码")
    if "nexus-tab-token" in text:
        raise RuntimeError(f"{path}: 仍包含浏览器 Bearer Token 存储")
    if 'sessionUser.role==="approver"' in text:
        raise RuntimeError(f"{path}: 仍包含旧审批角色判断")
    if text != original:
        path.write_text(text, "utf-8")
    print(f"patched {path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: patch_frontend_oidc.py <index.html> [index.html.tmpl]")
    for filename in sys.argv[1:]:
        patch(Path(filename))
