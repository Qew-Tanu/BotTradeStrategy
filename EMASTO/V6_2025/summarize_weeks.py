import re
import sys
sys.stdout.reconfigure(encoding='utf-8')

def parse_markdown():
    with open('simulation_100usd.md', 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.split('\n')
    
    profit_weeks = []
    loss_weeks = []
    blown_weeks = []
    
    for line in lines:
        if line.startswith('| 2025-W'):
            # Example: | 2025-W01 | 12 | ✅ รอด | $328.53 | **$228.53** |
            cols = [c.strip() for c in line.split('|') if c.strip()]
            week = cols[0]
            status = cols[2]
            pnl_str = cols[4].replace('**', '').replace('$', '').replace(',', '')
            pnl = float(pnl_str)
            
            if 'แตก' in status:
                blown_weeks.append((week, pnl))
            elif pnl > 0:
                profit_weeks.append((week, pnl))
            else:
                loss_weeks.append((week, pnl))

    print(f"=== สัปดาห์ที่ทำกำไร ({len(profit_weeks)} สัปดาห์) ===")
    for w, p in profit_weeks:
        print(f"{w}: +${p:.2f}")
    print(f"รวมกำไร: +${sum([p for w, p in profit_weeks]):.2f}\n")

    print(f"=== สัปดาห์ที่ขาดทุน (แต่รอด ไม่แตก) ({len(loss_weeks)} สัปดาห์) ===")
    for w, p in loss_weeks:
        print(f"{w}: ${p:.2f}")
    print(f"รวมขาดทุน: ${sum([p for w, p in loss_weeks]):.2f}\n")

    print(f"=== สัปดาห์ที่พอร์ตแตก ({len(blown_weeks)} สัปดาห์) ===")
    for w, p in blown_weeks:
        print(f"{w}: ${p:.2f}")
    print(f"รวมขาดทุนจากพอร์ตแตก: ${sum([p for w, p in blown_weeks]):.2f}\n")
    
    net = sum([p for w, p in profit_weeks]) + sum([p for w, p in loss_weeks]) + sum([p for w, p in blown_weeks])
    print(f"NET PROFIT = ${net:.2f}")

parse_markdown()
