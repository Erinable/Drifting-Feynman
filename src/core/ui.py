import unicodedata

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class UI:
    @staticmethod
    def get_visual_width(text):
        """Calculate the visual width of a string (considering CJK characters)."""
        import re
        # Remove ANSI escape codes before calculating width
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        plain_text = ansi_escape.sub('', text)

        width = 0
        for char in plain_text:
            # Most emojis and CJK characters are double-width (Wide, Fullwidth)
            # 'Ambiguous' (A) characters like stars are mostly 1-width in modern terminals
            if unicodedata.east_asian_width(char) in ('W', 'F'):
                width += 2
            else:
                width += 1
        return width

    @staticmethod
    def align_text(text, width, align='left'):
        """Align text with visual width awareness."""
        v_width = UI.get_visual_width(text)
        padding = max(0, width - v_width)
        if align == 'left':
            return text + ' ' * padding
        elif align == 'right':
            return ' ' * padding + text
        return ' ' * (padding // 2) + text + ' ' * (padding - padding // 2)

    @staticmethod
    def print_header(text):
        v_width = UI.get_visual_width(text)
        print(f"\n{Colors.BLUE}{Colors.BOLD}╔" + "═"*(v_width+4) + "╗")
        print(f"║  {text}  ║")
        print(f"╚" + "═"*(v_width+4) + f"╝{Colors.ENDC}")

    @staticmethod
    def print_success(text):
        print(f"{Colors.GREEN}✅ {text}{Colors.ENDC}")

    @staticmethod
    def print_fail(text):
        print(f"{Colors.RED}❌ {text}{Colors.ENDC}")

    @staticmethod
    def print_info(text):
        print(f"{Colors.CYAN}ℹ️  {text}{Colors.ENDC}")

    @staticmethod
    def print_warning(text):
        print(f"{Colors.YELLOW}⚠️  {text}{Colors.ENDC}")

    @staticmethod
    def print_hint(text):
        print(f"  {Colors.YELLOW}💡 Hint: {text}{Colors.ENDC}")

    @staticmethod
    def print_title(text):
        print(f"\n{Colors.CYAN}{Colors.BOLD}--- {text} ---{Colors.ENDC}")

    @staticmethod
    def print_progress_bar(current, total, width=40):
        percent = (current / total) if total > 0 else 0
        filled = int(width * percent)
        bar = "█" * filled + "░" * (width - filled)
        print(f"Progress: {Colors.CYAN}[{bar}] {percent*100:.1f}% ({current}/{total}){Colors.ENDC}")

    @staticmethod
    def print_skill_chart(area_mastery):
        if not area_mastery: return
        UI.print_title("技能地图 (Knowledge Map)")
        for area_id, data in area_mastery.items():
            percent = (data["earned_xp"] / data["total_xp"]) if data["total_xp"] > 0 else 0
            filled = int(20 * percent)
            bar = "█" * filled + "░" * (20 - filled)

            color = Colors.GREEN if percent == 1 else Colors.CYAN
            title_padded = UI.align_text(data['title'], 30)
            print(f"{title_padded} | {color}{bar}{Colors.ENDC} {percent*100:.0f}%")

    @staticmethod
    def print_player_card(stats, title):
        UI.print_header("PLAYER PROFILE")
        print(f"{Colors.BOLD}称号 (Title) : {Colors.YELLOW}{title}{Colors.ENDC}")
        print(f"{Colors.BOLD}等级 (Level) : {Colors.CYAN}{stats['level']}{Colors.ENDC}")
        print(f"{Colors.BOLD}总经验 (XP)  : {Colors.CYAN}{stats['total_xp']} / {stats['max_xp']}{Colors.ENDC}")

        UI.print_divider(45)
        UI.print_progress_bar(stats['completed_count'], stats['total_count'])
        UI.print_divider(45)

        UI.print_skill_chart(stats['area_mastery'])
        print("="*45 + "\n")

    @staticmethod
    def print_table(headers, rows, col_spacing=2):
        """Print a perfectly aligned table with dynamic column widths."""
        if not headers: return

        num_cols = len(headers)
        # Initialize widths with header widths
        col_widths = [UI.get_visual_width(h) for h in headers]

        # Scan all rows to find max width per column
        for row in rows:
            for i in range(min(num_cols, len(row))):
                val_str = str(row[i])
                col_widths[i] = max(col_widths[i], UI.get_visual_width(val_str))

        # 1. Print Header
        header_parts = []
        for i, h in enumerate(headers):
            padded = UI.align_text(f"{Colors.UNDERLINE}{h}{Colors.ENDC}", col_widths[i])
            header_parts.append(padded)
        print(" | ".join(header_parts))

        # 2. Print Divider
        total_width = sum(col_widths) + (num_cols - 1) * 3
        print("-" * total_width)

        # 3. Print Rows
        for row in rows:
            row_parts = []
            for i in range(num_cols):
                val = str(row[i]) if i < len(row) else ""
                padded = UI.align_text(val, col_widths[i])
                row_parts.append(padded)
            print(" | ".join(row_parts))

    @staticmethod
    def print_divider(width=45):
        print("-" * width)

    @staticmethod
    def print_table_row(col1, col2, width1=30):
        c1 = UI.align_text(str(col1), width1)
        print(f"{c1} | {col2}")
