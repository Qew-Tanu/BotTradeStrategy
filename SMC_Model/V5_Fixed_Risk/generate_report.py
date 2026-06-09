import pandas as pd

def generate_report():
    try:
        df = pd.read_csv('trades_SMC.csv')
    except Exception as e:
        print("Could not read trades_SMC.csv")
        return
        
    df['Entry_Time'] = pd.to_datetime(df['Entry_Time'])
    df['Month'] = df['Entry_Time'].dt.strftime('%Y-%m')
    df['Week'] = df['Entry_Time'].dt.strftime('%Y-W%W')
    
    def calc_stats(group):
        total = len(group)
        wins = len(group[group['PnL'] > 0])
        be = len(group[group['PnL'] == 0])
        win_rate = (wins / total) * 100 if total > 0 else 0
        net_pnl = group['PnL'].sum()
        
        cum_pnl = group['PnL'].cumsum()
        peak = cum_pnl.cummax()
        dd = peak - cum_pnl
        max_dd = -dd.max()
        
        return pd.Series({
            'จำนวนเทรด': total,
            'ชนะ (Wins)': wins,
            'เสมอ (BE)': be,
            'Win Rate': f"{win_rate:.2f}%",
            '**Net PnL**': f"${net_pnl:.2f}",
            '**Max DD**': f"${max_dd:.2f}"
        })

    monthly = df.groupby('Month').apply(calc_stats, include_groups=False).reset_index()
    weekly = df.groupby('Week').apply(calc_stats, include_groups=False).reset_index()
    
    with open('report.md', 'w', encoding='utf-8') as f:
        f.write("## สรุปผลกำไรรายเดือน (Monthly Performance)\n")
        f.write("| เดือน (Month) | จำนวนเทรด | ชนะ (Wins) | เสมอ (BE) | Win Rate | **Net PnL** | **Max DD** |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for _, row in monthly.iterrows():
            f.write(f"| {row['Month']} | {row['จำนวนเทรด']} | {row['ชนะ (Wins)']} | {row['เสมอ (BE)']} | {row['Win Rate']} | **{row['**Net PnL**']}** | {row['**Max DD**']} |\n")
            
        f.write("\n## สรุปผลกำไรรายสัปดาห์ (Weekly Performance)\n")
        f.write("| สัปดาห์ (Week) | จำนวนเทรด | ชนะ (Wins) | เสมอ (BE) | Win Rate | **Net PnL** | **Max DD** |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for _, row in weekly.iterrows():
            f.write(f"| {row['Week']} | {row['จำนวนเทรด']} | {row['ชนะ (Wins)']} | {row['เสมอ (BE)']} | {row['Win Rate']} | **{row['**Net PnL**']}** | {row['**Max DD**']} |\n")

    print("report.md generated successfully.")

if __name__ == "__main__":
    generate_report()
