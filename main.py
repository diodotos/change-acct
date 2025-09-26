import argparse
import curses
import os
from pathlib import Path
import google.cloud.firestore as fs
from dotenv import load_dotenv, set_key
from typing import List, Dict, Any, Optional, TypeAlias, Tuple

Company: TypeAlias = Dict[str, Any]
User: TypeAlias = Dict[str, Any]

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=("company", "user"),
        default="company",
        help="Selection mode: 'company' (default) or 'user'.",
    )
    return parser.parse_args()

def _init() -> None:
    os.environ["GRPC_VERBOSITY"] = "ERROR"
    global db, c_ref, u_ref, dotenv_path
    db = fs.Client()
    c_ref = db.collection("companies")
    u_ref = db.collection("users")
    dotenv_path = Path(__file__).parent / ".env"
    if not dotenv_path.exists():
        with open(dotenv_path, "w") as f:
            f.write("\n")

def query_for_company_name(name: str) -> List[Company]:
    cands: List[Company] = []
    for c in c_ref.stream():
        c_name: str = c.get("name")
        if name.lower() in c_name.lower():
            c_dict: Company = c.to_dict()
            c_dict["id"] = c.id
            cands.append(c_dict)
    return cands

def query_for_user_name(name: str) -> List[User]:
    cands: List[User] = []
    for u in u_ref.stream():
        u_name: str = u.get("name")
        if name.lower() in u_name.lower():
            u_dict: User = u.to_dict()
            u_dict["id"] = u.id
            cands.append(u_dict)
    return cands

def main() -> None:
    args = parse_args()
    _init()

    def draw_header(stdscr, lines: List[str]) -> int:
        stdscr.clear()
        max_y, max_x = stdscr.getmaxyx()
        y = 0
        for text in lines:
            stdscr.addnstr(y, 0, text, max_x - 1)
            y += 1
        stdscr.hline(y, 0, ord("-"), max_x - 1)
        stdscr.refresh()
        return y + 1

    def input_box(stdscr, start_y: int, prompt: str, initial: str = "") -> str:
        curses.noecho()
        max_y, max_x = stdscr.getmaxyx()
        stdscr.addnstr(start_y, 0, f"{prompt}", max_x - 1)
        stdscr.clrtoeol()
        stdscr.refresh()
        stdscr.move(start_y, len(prompt))
        buffer = list(initial)
        while True:
            ch = stdscr.getch()
            if ch in (curses.KEY_ENTER, 10, 13):
                break
            if ch in (curses.KEY_BACKSPACE, 127, 8):
                if buffer:
                    buffer.pop()
                    # Rewrite the input area and clear one extra char
                    stdscr.addnstr(start_y, len(prompt), "".join(buffer), max_x - len(prompt) - 1)
                    # Clear trailing char if any
                    stdscr.addch(start_y, min(max_x - 2, len(prompt) + len(buffer)), ord(' '))
                # Always re-position cursor even if empty
                stdscr.move(start_y, len(prompt) + len(buffer))
                continue
            if ch == 27:  # ESC to cancel
                buffer = []
                break
            if 32 <= ch <= 126:
                if len(prompt) + len(buffer) < max_x - 1:
                    buffer.append(chr(ch))
                    stdscr.addnstr(start_y, len(prompt), "".join(buffer), max_x - len(prompt) - 1)
                    stdscr.move(start_y, len(prompt) + len(buffer))
        return "".join(buffer).strip()

    def select_list(stdscr, start_y: int, items: List[str]) -> int:
        max_y, max_x = stdscr.getmaxyx()
        index = 0
        top = 0
        visible = max(1, max_y - start_y - 1)
        while True:
            # Draw items
            for i in range(visible):
                row = start_y + i
                stdscr.move(row, 0)
                stdscr.clrtoeol()
                item_idx = top + i
                if item_idx >= len(items):
                    continue
                prefix = "> " if item_idx == index else "  "
                stdscr.addnstr(row, 0, prefix + items[item_idx], max_x - 1)
            stdscr.refresh()

            ch = stdscr.getch()
            if ch in (curses.KEY_ENTER, 10, 13):
                return index
            if ch in (27,):  # ESC cancels
                return -1
            if ch in (curses.KEY_UP, ord('k')):
                index = max(0, index - 1)
                if index < top:
                    top = index
            if ch in (curses.KEY_DOWN, ord('j')):
                index = min(len(items) - 1, index + 1)
                if index >= top + visible:
                    top = index - visible + 1

    def confirm(stdscr, message: str) -> bool:
        max_y, max_x = stdscr.getmaxyx()
        win_h = 5
        win_w = min(max_x - 4, max(24, len(message) + 10))
        win_y = max(0, (max_y - win_h) // 2)
        win_x = max(0, (max_x - win_w) // 2)
        win = curses.newwin(win_h, win_w, win_y, win_x)
        win.box()
        win.addnstr(1, 2, message, win_w - 4)
        win.addnstr(3, 2, "[y] Yes    [n] No", win_w - 4)
        win.refresh()
        result = False
        while True:
            ch = win.getch()
            if ch in (ord('y'), ord('Y')):
                result = True
                break
            if ch in (ord('n'), ord('N'), 27, 10, 13):
                result = False
                break
        del win
        stdscr.touchwin()
        stdscr.refresh()
        return result

    def get_current_context() -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
        load_dotenv(dotenv_path)
        curr_user_id: Optional[str] = os.getenv("CURRENT_USER")
        curr_user_name: Optional[str] = None
        curr_company_id: Optional[str] = None
        curr_company_name: Optional[str] = None
        if curr_user_id:
            curr_user_ref = u_ref.document(curr_user_id)
            snap = curr_user_ref.get()
            if snap.exists:
                user = snap.to_dict()
                curr_user_name = user.get("name")
                curr_company_id = user.get("associated_company")
                if curr_company_id:
                    comp_ref = c_ref.document(curr_company_id)
                    comp_snap = comp_ref.get()
                    if comp_snap.exists:
                        comp = comp_snap.to_dict()
                        curr_company_name = comp.get("name")
        return curr_user_id, curr_user_name, curr_company_id, curr_company_name

    def tui(stdscr):
        curses.curs_set(1)
        curr_user_id, curr_user_name, curr_company_id, curr_company_name = get_current_context()
        header_lines = [
            f"Mode: {args.mode}",
            f"Current user: {curr_user_name or 'unset'} ({curr_user_id or '-'})",
            f"Current company: {curr_company_name or 'unset'} ({curr_company_id or '-'})",
            "",
        ]
        start_y = draw_header(stdscr, header_lines)

        if args.mode == "user":
            query = input_box(stdscr, start_y, "Search users: ")
            results = query_for_user_name(query) if query else []
            labels = [f"{u.get('name','')} ({u.get('id','')})" for u in results]
            if not labels:
                stdscr.addstr(start_y + 2, 0, "No users found. Press any key to exit.")
                stdscr.getch()
                return
            sel = select_list(stdscr, start_y + 1, labels)
            if sel < 0:
                return
            selected = results[sel]
            set_key(dotenv_path, "CURRENT_USER", selected["id"]) 
        else:
            if not curr_user_id:
                start_y2 = start_y + 0
                stdscr.addstr(start_y2, 0, "Error: CURRENT_USER is not set. Run with --mode user first.")
                stdscr.getch()
                return
            query = input_box(stdscr, start_y, "Search companies: ")
            results = query_for_company_name(query) if query else []
            labels = [f"{c.get('name','')} ({c.get('id','')})" for c in results]
            if not labels:
                stdscr.addstr(start_y + 2, 0, "No companies found. Press any key to exit.")
                stdscr.getch()
                return
            sel = select_list(stdscr, start_y + 1, labels)
            if sel < 0:
                return
            selected = results[sel]
            if confirm(stdscr, f"Change company to {selected.get('name')} ({selected.get('id')})?"):
                # Update Firestore
                user_ref = u_ref.document(curr_user_id)
                user_ref.update({"associated_company": selected["id"]})

    curses.wrapper(tui)

if __name__ == "__main__":
    main()
