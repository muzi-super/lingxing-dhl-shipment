from core.logger import get_logger
from core.db_client import db

logger = get_logger(__name__)

SELECT_MENUS_SQL = """
SELECT
    id,
    parent_id,
    name,
    path,
    component,
    redirect,
    permission_key,
    meta_title,
    meta_icon,
    sort,
    hidden
FROM 
    sys_menus
WHERE 
    hidden = 0
ORDER BY
    sort
"""


def _build_tree(rows):
    """把扁平的 dict 行按 parent_id 组装成嵌套树。"""
    nodes = {}
    for row in rows:
        nodes[row["id"]] = {
            "id": row["id"],
            "parentId": row["parent_id"] or 0,
            "name": row["name"],
            "path": row["path"],
            "component": row["component"],
            "redirect": row["redirect"],
            "meta": {
                "title": row["meta_title"] or "",
                "icon": row["meta_icon"] or "",
            },
            "sort": row["sort"] or 0,
            "hidden": bool(row["hidden"]),
            "permission_key": row["permission_key"],
            "children": [],
        }

    tree = []
    for node in nodes.values():
        parent_id = node["parentId"]
        if parent_id and parent_id in nodes:
            nodes[parent_id]["children"].append(node)
        else:
            tree.append(node)
    return tree


def _filter_menu(tree, perms: set) -> list:
    out = []
    for item in tree:
        key = item["permission_key"]
        # 目录节点（无 permission_key）：不校验自己，只看子项
        if key and key not in perms:
            continue
        node = {k: v for k, v in item.items() if k not in ("children", "permission_key")}
        if item["children"]:
            kids = _filter_menu(item["children"], perms)
            if not kids:
                continue  # 子项全无权限 → 整个目录也不展示
            node["children"] = kids
        out.append(node)
    return out


async def get_menus(claims):
    perms = set(claims.get("perms", []))

    rows = await db.query(SELECT_MENUS_SQL)
    logger.debug(f"查询菜单原始数据: {len(rows)} 条, user={claims.get('sub')}")

    tree = _build_tree(rows)  # parent_id 分组拼嵌套，同级已按 sort 有序
    data = _filter_menu(tree, perms)

    return {"code": 200, "data": data}
