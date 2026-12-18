"""以纯文本生成可用于 WebView2 NavigateToString 的离线页面。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def read(name):
    return (ROOT / name).read_text(encoding="utf-8")

def render(payload=None):
    # 仅显式不传数据时提供演示集。实际接入不把样例带入页面。
    if payload is None:
        data = read("demo.js") + "\nconst initialData = makeDemo();"
    else:
        val = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        data = "const initialData = JSON.parse(" + json.dumps(val,ensure_ascii=False).replace("<", "\\u003c").replace("\u2028","\\u2028").replace("\u2029","\\u2029") + ");"
    modules = ["geo.js","model.js","catalog.js","sourcing.js","explore-ui.js",
               "atlas.js","regional.js","season.js","lookup.js","review.js","layers.js","nutrition.js","discoveries.js","sourcing-actions.js"]
    if payload is None:
        modules.append("orchard.js")
    scripts = "\n".join([*(read(f) for f in modules),data,read("app.js")])
    styles="\n".join(read(name) for name in ("fonts.css","workbench.css","screen.css","sourcing.css","nutrition.css","regional.css"))
    return (read("shell.html").replace("/*STYLE*/",styles)
            .replace("<!--ICONS-->",read("icons.svg")).replace("/*SCRIPT*/",scripts))

def preview_profile():
    """同一份演示数据，首屏直接展示云南蓝莓的商品档案。"""
    page = render().replace("<title>寻鲜 · 时令选品</title>",
                            "<title>寻鲜 · 双栏商品档案 · 云南蓝莓</title>")
    return page.replace("</script></body>", "if (db?.demo && byId('blue')) {setCategory([]); detail('blue')}\n</script></body>")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="构建寻鲜买手工作台")
    parser.add_argument("input",nargs="?",help="本轮结果、DeepSeek 结果或工作台数据 JSON")
    parser.add_argument("-o","--output",type=Path)
    args=parser.parse_args()
    obj=json.loads(Path(args.input).read_text(encoding='utf-8-sig')) if args.input else None
    if args.input and not isinstance(obj,dict):
        parser.error("输入文件应为 JSON 对象")
    html=render(obj)
    dest=args.output or ROOT/("寻鲜-数据预览.html" if args.input else "寻鲜.html")
    dest.write_text(html,encoding="utf-8")
    print(dest,len(html.encode("utf-8")),"bytes")
    if not args.input and not args.output:
        preview = ROOT / "寻鲜-双栏商品档案.html"
        preview.write_text(preview_profile(), encoding="utf-8")
        print(preview)

