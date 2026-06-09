import pandas as pd

trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])

trades['YearMonth'] = trades['Entry_Time'].dt.strftime('%Y-%m')
trades['YearWeek'] = trades['Entry_Time'].dt.strftime('%Y-W%V')

def calc_stats(df):
    total = len(df)
    if total == 0:
        return 0, 0, 0, 0, 0, 0
    wins = len(df[df['PnL'] > 0])
    bes = len(df[df['PnL'] == 0])
    pnl = df['PnL'].sum()
    win_rate = (wins / total) * 100
    
    # Calculate Max Drawdown within this period (assuming reset at start)
    cumulative_pnl = df['PnL'].cumsum()
    max_dd = (cumulative_pnl.cummax() - cumulative_pnl).max()
    if pd.isna(max_dd) or max_dd < 0: # If it only goes up, DD is 0
        max_dd = 0
        
    return total, wins, bes, pnl, win_rate, max_dd

with open('report.md', 'w', encoding='utf-8') as f:
    f.write("## สรุปผลกำไรรายเดือน (Monthly Performance)\n")
    f.write("| เดือน (Month) | จำนวนเทรด | ชนะ (Wins) | เสมอ (BE) | Win Rate | **Net PnL** | **Max DD** |\n")
    f.write("|---|---|---|---|---|---|---|\n")
    monthly = trades.groupby('YearMonth')
    for name, group in monthly:
        total, wins, bes, pnl, wr, max_dd = calc_stats(group)
        f.write(f"| {name} | {total} | {wins} | {bes} | {wr:.2f}% | **{pnl:.2f}** | {-max_dd:.2f} |\n")

    f.write("\n## สรุปผลกำไรรายสัปดาห์ (Weekly Performance)\n")
    f.write("| สัปดาห์ (Week) | จำนวนเทรด | ชนะ (Wins) | เสมอ (BE) | Win Rate | **Net PnL** | **Max DD** |\n")
    f.write("|---|---|---|---|---|---|---|\n")
    weekly = trades.groupby('YearWeek')
    week_stats = []
    for name, group in weekly:
        total, wins, bes, pnl, wr, max_dd = calc_stats(group)
        week_stats.append({'Week': name, 'Trades': total, 'Wins': wins, 'BEs': bes, 'PnL': pnl, 'WinRate': wr, 'MaxDD': max_dd})

    week_df = pd.DataFrame(week_stats).sort_values('Week')
    for _, row in week_df.iterrows():
        f.write(f"| {row['Week']} | {row['Trades']} | {row['Wins']} | {row['BEs']} | {row['WinRate']:.2f}% | **{row['PnL']:.2f}** | {-row['MaxDD']:.2f} |\n")
