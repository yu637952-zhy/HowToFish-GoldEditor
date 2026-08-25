# -*- coding: utf-8 -*-
"""
How to Fish 金币修改器 (Gold Editor)
====================================

只修改存档文件里的 "Money" 字段，其余内容一律不动。
每次写入前都会自动备份原文件，可随时还原。

存档位置 (自动检测):
    %USERPROFILE%\\AppData\\LocalLow\\Dazed Games\\How to Fish\\Saves\\

用法:
    1. 先关闭游戏 (游戏运行时会在退出时覆盖存档)。
    2. 运行本脚本:  python GoldEditor.py
    3. 选择存档 -> 输入新金币数 -> 点"写入金币"。

也可以纯命令行使用:
    python GoldEditor.py              # 显示当前金币
    python GoldEditor.py set 999999   # 直接把金币改成 999999
    python GoldEditor.py set 999999 "G"   # 指定存档名 (默认 G)
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time


# ----------------------------------------------------------------------------
# 核心逻辑 (与界面无关, 方便单独测试)
# ----------------------------------------------------------------------------

GAME_DIR_NAME = "How to Fish"
COMPANY_DIR = "Dazed Games"
SAVE_DIR_NAME = "Saves"


def default_save_dir():
    """返回默认存档目录。"""
    base = os.environ.get("USERPROFILE", "")
    return os.path.join(
        base, "AppData", "LocalLow", COMPANY_DIR, GAME_DIR_NAME, SAVE_DIR_NAME
    )


def is_save_file(path):
    """判断一个 .txt 是否包含顶层 "Money" 字段 (即角色存档)。"""
    if not path.lower().endswith(".txt"):
        return False
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        return isinstance(data, dict) and "Money" in data
    except Exception:
        return False


def find_saves(save_dir=None):
    """扫描存档目录, 返回 [{path, name, money}, ...]。"""
    save_dir = save_dir or default_save_dir()
    result = []
    if not os.path.isdir(save_dir):
        return result
    for fn in sorted(os.listdir(save_dir)):
        if not fn.lower().endswith(".txt"):
            continue
        path = os.path.join(save_dir, fn)
        if not is_save_file(path):
            continue
        money = read_money(path)
        name = os.path.splitext(fn)[0]
        result.append({"path": path, "name": name, "money": money})
    return result


def read_money(path):
    """读取存档中的 Money 值, 失败返回 None。"""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        return data.get("Money")
    except Exception:
        return None


def backup_file(path):
    """复制一份带时间戳的备份, 返回备份文件路径。"""
    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup = "%s.bak_%s" % (path, stamp)
    shutil.copy2(path, backup)
    return backup


def apply_money(path, new_money):
    """
    把存档里的 "Money" 改成 new_money。

    做法: 用正则只替换 "Money" 这一处, 文件其余字节完全不动,
    最后再整体解析一遍确认 JSON 依然合法。

    返回 (backup_path, old_money)。
    """
    if not os.path.isfile(path):
        raise FileNotFoundError("存档不存在: %s" % path)

    with open(path, "r", encoding="utf-8-sig") as f:
        raw = f.read()

    old = read_money(path)

    # 只匹配 "Money": 数字 (整数, 兼容小数)
    pattern = re.compile(r'("Money"\s*:\s*)-?\d+(?:\.\d+)?')
    new_raw, count = pattern.subn(
        lambda m: m.group(1) + str(new_money), raw, count=1
    )
    if count == 0:
        raise ValueError("在存档中找不到 \"Money\" 字段, 未做任何修改。")

    # 校验替换后的文件仍是合法 JSON
    json.loads(new_raw)

    backup_path = backup_file(path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_raw)

    return backup_path, old


def parse_int(s):
    """把用户输入解析成非负整数, 失败抛异常。"""
    s = s.strip()
    if not s:
        raise ValueError("请输入数字")
    try:
        v = int(s)
    except ValueError:
        raise ValueError("只能输入整数, 例如 999999")
    if v < 0:
        raise ValueError("金币不能是负数")
    return v


def is_game_running():
    """检测游戏进程是否在运行。"""
    try:
        out = subprocess.run(
            ["tasklist"], capture_output=True, text=True, timeout=10
        )
        return "How to Fish.exe" in out.stdout
    except Exception:
        return False


# ----------------------------------------------------------------------------
# 命令行模式
# ----------------------------------------------------------------------------

def run_cli(argv):
    saves = find_saves()
    if not saves:
        print("未找到存档。请确认游戏至少创建过一个角色存档。")
        print("查找目录: %s" % default_save_dir())
        return 1

    if len(argv) >= 2 and argv[1] in ("set", "s"):
        new_money = parse_int(argv[2]) if len(argv) >= 3 else None
        if new_money is None:
            print("用法: python GoldEditor.py set <金币数> [存档名]")
            return 2
        target_name = argv[3] if len(argv) >= 4 else "G"
        save = next((s for s in saves if s["name"] == target_name), None)
        if save is None:
            print("找不到名为 %r 的存档, 现有存档: %s"
                  % (target_name, ", ".join(s["name"] for s in saves)))
            return 3
        backup, old = apply_money(save["path"], new_money)
        print("完成! 存档 %r: %s -> %s" % (save["name"], old, new_money))
        print("备份已保存到: %s" % backup)
        return 0

    # 默认: 显示当前金币
    print("当前存档金币:")
    for s in saves:
        print("  [%s] 金币 = %s" % (s["name"], s["money"]))
    print("\n修改示例: python GoldEditor.py set 999999")
    return 0


# ----------------------------------------------------------------------------
# 图形界面模式
# ----------------------------------------------------------------------------

def run_gui():
    import tkinter as tk
    from tkinter import ttk, messagebox

    root = tk.Tk()
    root.title("How to Fish 金币修改器")
    root.resizable(False, False)
    root.geometry("420x300")

    frm = ttk.Frame(root, padding=16)
    frm.pack(fill="both", expand=True)

    # 存档目录
    ttk.Label(frm, text="存档目录:").grid(row=0, column=0, sticky="w")
    dir_var = tk.StringVar(value=default_save_dir())
    ttk.Entry(frm, textvariable=dir_var, width=48).grid(
        row=0, column=1, columnspan=2, sticky="we", pady=2
    )

    # 存档选择
    ttk.Label(frm, text="存档:").grid(row=1, column=0, sticky="w", pady=6)
    save_var = tk.StringVar()
    save_combo = ttk.Combobox(frm, textvariable=save_var, state="readonly", width=20)
    save_combo.grid(row=1, column=1, sticky="w")

    # 当前金币
    ttk.Label(frm, text="当前金币:").grid(row=2, column=0, sticky="w", pady=6)
    cur_var = tk.StringVar(value="-")
    ttk.Label(frm, textvariable=cur_var, font=("Segoe UI", 11, "bold")).grid(
        row=2, column=1, sticky="w"
    )

    # 新金币
    ttk.Label(frm, text="新金币数:").grid(row=3, column=0, sticky="w", pady=6)
    new_var = tk.StringVar()
    ttk.Entry(frm, textvariable=new_var, width=24).grid(row=3, column=1, sticky="w")

    # 状态栏
    status_var = tk.StringVar(value="就绪")
    ttk.Label(frm, textvariable=status_var, foreground="#555").grid(
        row=5, column=0, columnspan=3, sticky="w", pady=(10, 0)
    )

    saves = []

    def refresh():
        nonlocal saves
        saves = find_saves(dir_var.get().strip())
        names = [s["name"] for s in saves]
        save_combo["values"] = names
        if names:
            save_combo.current(0)
            update_cur()
            status_var.set("已加载 %d 个存档" % len(saves))
        else:
            cur_var.set("-")
            status_var.set("未找到存档, 请检查目录")
        return names

    def update_cur():
        idx = save_combo.current()
        if 0 <= idx < len(saves):
            m = saves[idx]["money"]
            cur_var.set(str(m) if m is not None else "读取失败")

    def on_select(_evt=None):
        update_cur()

    save_combo.bind("<<ComboboxSelected>>", on_select)

    def do_write():
        if is_game_running():
            if not messagebox.askyesno(
                "游戏正在运行",
                "检测到游戏仍在运行。\n游戏退出时会覆盖存档, 建议先关闭游戏。\n\n"
                "仍然继续吗?",
            ):
                return
        idx = save_combo.current()
        if idx < 0 or idx >= len(saves):
            messagebox.showwarning("提示", "请先选择存档")
            return
        try:
            new_money = parse_int(new_var.get())
        except ValueError as e:
            messagebox.showerror("输入错误", str(e))
            return
        save = saves[idx]
        try:
            backup, old = apply_money(save["path"], new_money)
        except Exception as e:
            messagebox.showerror("写入失败", str(e))
            return
        cur_var.set(str(new_money))
        status_var.set("成功: %s -> %s (备份: %s)"
                       % (old, new_money, os.path.basename(backup)))
        messagebox.showinfo("完成", "金币已改为 %s\n\n备份: %s"
                            % (new_money, backup))

    btn_row = ttk.Frame(frm)
    btn_row.grid(row=4, column=0, columnspan=3, sticky="w", pady=8)
    ttk.Button(btn_row, text="刷新", command=refresh).pack(side="left")
    ttk.Button(btn_row, text="写入金币", command=do_write).pack(side="left", padx=8)

    refresh()
    root.mainloop()
    return 0


# ----------------------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(run_cli(sys.argv))
    try:
        sys.exit(run_gui())
    except Exception:
        # 没有图形环境时回退到命令行
        sys.exit(run_cli(sys.argv))
