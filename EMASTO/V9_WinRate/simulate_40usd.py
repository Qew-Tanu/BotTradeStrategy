import pandas as pd

# Load trades from 2025
trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['YearWeek'] = trades['Entry_Time'].dt.strftime('%Y-W%V')

weekly = trades.groupby('YearWeek')

results = []
for name, group in weekly:
    group = group.sort_values('Entry_Time')
    balance = 40.0
    trades_taken = 0
    blown = False
    
    for idx, trade in group.iterrows():
        # Assume 0.01 Lot (1 point = 1 USD)
        balance += trade['PnL']
        trades_taken += 1
        
        # If balance hits 0 or below, account is blown for the week
        if balance <= 0:
            balance = 0
            blown = True
            break # Stop trading for the rest of the week
            
    profit = balance - 40.0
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
total_capital_used = len(res_df) * 40.0

with open('simulation_40usd.md', 'w', encoding='utf-8') as f:
    f.write("# ผลจำลองระบบ V6_2025: เติมเงินสัปดาห์ละ 40 USD\n\n")
    f.write("สมมติฐาน:\n")
    f.write("- เทรดด้วยขนาด **0.01 Lot** เสมอ (1 จุดทองคำ = 1 USD)\n")
    f.write("- โอนเงินเข้าพอร์ตทุกเช้าวันจันทร์ **40 USD**\n")
    f.write("- ถ้ายอดเงินลดลงเหลือ 0 (พอร์ตแตก) จะ **หยุดเทรดทันที** แล้วรอเติมเงินใหม่สัปดาห์หน้า\n\n")
    
    f.write("## 📊 สรุปผลรวมตลอดปี 2025\n")
    f.write(f"- ทุนหมุนเวียนที่ใช้ไปทั้งหมด (52 สัปดาห์): **${total_capital_used:.2f}**\n")
    f.write(f"- จำนวนสัปดาห์ที่พอร์ตแตก (ลบ 40$ เต็ม): **{blown_weeks} สัปดาห์** (จาก {len(res_df)} สัปดาห์)\n")
    f.write(f"- กำไรสุทธิหลังหักลบสัปดาห์ที่พอร์ตแตกแล้ว: **${total_profit:.2f}**\n")
    roi = (total_profit / total_capital_used) * 100
    f.write(f"- ผลตอบแทน (ROI) จากทุนหมุนเวียน: **{roi:.2f}%**\n\n")

    f.write("## สรุปรายสัปดาห์\n")
    f.write("| สัปดาห์ (Week) | สัญญาณจากระบบ | เข้าเทรดจริง | พอร์ตแตก? | ยอดเงินวันศุกร์ | **กำไร/ขาดทุนสุทธิ** |\n")
    f.write("|---|---|---|---|---|---|\n")
    
    for _, row in res_df.iterrows():
        blown_str = "💥 แตก" if row['Blown'] else "✅ รอด"
        f.write(f"| {row['Week']} | {row['Total_Signals']} | {row['Trades_Taken']} | {blown_str} | ${row['End_Balance']:.2f} | **${row['Net_Profit']:.2f}** |\n")

print("Simulation finished. Report saved to simulation_40usd.md")
