import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

print("Loading data for plotting...")
df = pd.read_pickle('processed_df.pkl')
trades = pd.read_csv('trades_V1.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['Exit_Time'] = pd.to_datetime(trades['Exit_Time'])

if len(trades) > 3:
    # Get 3 trades (e.g. 1 win, 1 loss, and 1 random)
    wins = trades[trades['PnL'] > 0]
    losses = trades[trades['PnL'] <= 0]
    sample_trades = pd.concat([wins.head(2), losses.head(1)])
    if len(sample_trades) < 3:
        sample_trades = trades.head(3)
else:
    sample_trades = trades

for idx, trade in sample_trades.iterrows():
    entry_time = trade['Entry_Time']
    exit_time = trade['Exit_Time']
    
    try:
        start_idx = df.index.get_loc(entry_time) - 100
        end_idx = df.index.get_loc(exit_time) + 50
    except Exception as e:
        print("Error locating index for trade", idx)
        continue
        
    start_idx = max(0, start_idx)
    end_idx = min(len(df)-1, end_idx)
    
    plot_df = df.iloc[start_idx:end_idx]
    
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                        vertical_spacing=0.03, subplot_titles=(f"Trade {idx} Price", 'Stochastic (9,5,3)'), 
                        row_width=[0.3, 0.7])
    
    # Candlestick
    fig.add_trace(go.Candlestick(x=plot_df.index, open=plot_df['Open'], high=plot_df['High'], low=plot_df['Low'], close=plot_df['Close'], name='Price'), row=1, col=1)
    
    # EMAs
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_12'], line=dict(color='blue', width=1.5), name='EMA 12 (1m)'), row=1, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_26'], line=dict(color='red', width=1.5), name='EMA 26 (1m)'), row=1, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_50_15m'], line=dict(color='black', width=2, dash='dash'), name='EMA 50 (15m)'), row=1, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_100_15m'], line=dict(color='gray', width=2, dash='dash'), name='EMA 100 (15m)'), row=1, col=1)
    
    # TP / SL rectangles
    if trade['Type'] == 'BUY':
        tp_color = "rgba(0, 255, 0, 0.3)"
        sl_color = "rgba(255, 0, 0, 0.3)"
    else:
        tp_color = "rgba(0, 255, 0, 0.3)"
        sl_color = "rgba(255, 0, 0, 0.3)"
        
    fig.add_shape(type="rect",
        x0=entry_time, y0=trade['Entry_Price'], x1=exit_time, y1=trade['TP'],
        line=dict(color="rgba(0,0,0,0)"), fillcolor=tp_color, row=1, col=1
    )
    fig.add_shape(type="rect",
        x0=entry_time, y0=trade['Entry_Price'], x1=exit_time, y1=trade['SL'],
        line=dict(color="rgba(0,0,0,0)"), fillcolor=sl_color, row=1, col=1
    )
    
    # Stochastics
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['Stoch_K'], line=dict(color='blue', width=1.5), name='%K'), row=2, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['Stoch_D'], line=dict(color='orange', width=1.5), name='%D'), row=2, col=1)
    fig.add_hline(y=80, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=20, line_dash="dash", line_color="green", row=2, col=1)
    
    result_text = "WIN" if trade['PnL'] > 0 else "LOSS"
    fig.update_layout(title=f"Trade {idx} [{trade['Type']}] - {result_text} (PnL: {trade['PnL']:.2f})", xaxis_rangeslider_visible=False, template="plotly_dark")
    fig.write_html(f"chart_trade_{idx}.html")

print("Generated HTML charts successfully.")
