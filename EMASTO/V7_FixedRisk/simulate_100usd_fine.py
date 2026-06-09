import pandas as pd
import numpy as np

trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['YearWeek'] = trades['Entry_Time'].dt.strftime('%Y-W%V')

weekly = trades.groupby('YearWeek')

def run_simulation():
    results = []
    
    for name, group in weekly:
        group = group.sort_values('Entry_Time')
        balance = 100.0
        trades_taken = 0
        blown = False
        
        for idx, trade in group.iterrows():
            balance += trade['PnL_USD']
            trades_taken += 1
            if balance <= 0:
                balance = 0
                blown = True
                break
                
        profit = balance - 100.0
        results.append({
            'Week': name,
            'Total_Signals': len(group),
            'Trades_Taken': trades_taken,
            'Blown': blown,
            'End_Balance': balance,
            'Net_Profit': profit
        })
    
    res_df = pd.DataFrame(results).sort_values('Week')
    total_profit = res_df['Net_Profit'].sum()
    blown_weeks = res_df['Blown'].sum()
    return res_df, total_profit, blown_weeks

print("=== V7 FIXED RISK SIMULATION (100 USD / Week) ===")
res, pnl, blown = run_simulation()
print(f"Blown Weeks: {blown} | Total Net Profit: ${pnl:.2f}")

with open('simulation_100usd.md', 'w', encoding='utf-8') as f:
    f.write(f"# ผลจำลองระบบ V7: Fixed Risk $20 / Trade (ทุน 100 USD/สัปดาห์)\n\n")
    f.write("สมมติฐาน:\n")
    f.write(f"- เทรดด้วยขนาด **Dynamic Lot** โดยจำกัดความเสี่ยงไม้ละ $20 (รวม Spread แล้ว)\n")
    f.write("- โอนเงินเข้าพอร์ตทุกเช้าวันจันทร์ **100 USD** (สัปดาห์เก่าถอนทิ้งหมด)\n")
    f.write("- ถ้ายอดเงินลดลงเหลือ 0 (พอร์ตแตก) จะ **หยุดเทรดทันที** แล้วรอเติมเงินใหม่ 100 USD สัปดาห์หน้า\n\n")
    
    total_cap = len(res) * 100.0
    f.write("## 📊 สรุปผลรวมตลอดปี\n")
    f.write(f"- จำนวนสัปดาห์ที่พอร์ตแตก: **{blown} สัปดาห์**\n")
    f.write(f"- ทุนหมุนเวียนที่ใช้ไปทั้งหมด ({len(res)} สัปดาห์): **${total_cap:,.2f}**\n")
    f.write(f"- กำไรสุทธิรวม (หักสัปดาห์ที่แตกแล้ว): **${pnl:,.2f}**\n")
    f.write(f"- ผลตอบแทน (ROI): **{(pnl/total_cap)*100:.2f}%**\n\n")

    f.write("## สรุปรายสัปดาห์\n")
    f.write("| สัปดาห์ (Week) | เข้าเทรดจริง | พอร์ตแตก? | ยอดเงินวันศุกร์ | **กำไร/ขาดทุนสุทธิ** |\n")
    f.write("|---|---|---|---|---|\n")
    
    for _, row in res.iterrows():
        blown_str = "💥 แตก" if row['Blown'] else "✅ รอด"
        f.write(f"| {row['Week']} | {row['Trades_Taken']} | {blown_str} | ${row['End_Balance']:,.2f} | **${row['Net_Profit']:,.2f}** |\n")
