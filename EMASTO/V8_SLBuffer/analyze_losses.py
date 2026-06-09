import pandas as pd

trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['Hour'] = trades['Entry_Time'].dt.hour

def analyze_by(df, col):
    stats = df.groupby(col).apply(lambda x: pd.Series({
        'Total': len(x),
        'Wins': len(x[x['PnL'] > 0]),
        'Losses': len(x[x['PnL'] < 0]),
        'WinRate': len(x[x['PnL'] > 0]) / len(x) * 100,
        'NetPnL': x['PnL'].sum()
    }))
    return stats

print("=== Performance by Hour of Day ===")
print(analyze_by(trades, 'Hour'))

# Let's also check performance by Trade Direction (Long/Short)
print("\n=== Performance by Direction ===")
print(analyze_by(trades, 'Type'))

