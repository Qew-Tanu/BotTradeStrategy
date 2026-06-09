import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

print("Loading data for plotting...")
df = pd.read_pickle('processed_df_V6.pkl')
trades = pd.read_csv('trades_V6.csv')
trades['Entry_Time'] = pd.to_datetime(trades['Entry_Time'])
trades['Exit_Time'] = pd.to_datetime(trades['Exit_Time'])

if len(trades) > 3:
    wins = trades[trades['PnL'] > 0]
    losses = trades[trades['PnL'] < 0]
    bes = trades[trades['PnL'] == 0]
    sample_trades = pd.concat([wins.head(1), bes.head(1), losses.head(1)])
    if len(sample_trades) < 3:
        sample_trades = trades.head(3)
else:
    sample_trades = trades

for idx, trade in sample_trades.iterrows():
    entry_time = trade['Entry_Time']
    exit_time = trade['Exit_Time']
    
    try:
        start_idx = df.index.get_loc(entry_time) - 150
        end_idx = df.index.get_loc(exit_time) + 50
    except Exception as e:
        print("Error locating index for trade", idx)
        continue
        
    start_idx = max(0, start_idx)
    end_idx = min(len(df)-1, end_idx)
    
    plot_df = df.iloc[start_idx:end_idx]
    
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, 
                        vertical_spacing=0.03, 
                        subplot_titles=(f"Trade {idx} - 5m Trend & BOS Level", f"1m Setup & TP 1:3", 'Stochastic (9,5,3)'), 
                        row_width=[0.2, 0.5, 0.3])
    
    # 1. 5m Chart
    fig.add_trace(go.Candlestick(x=plot_df.index, open=plot_df['Open_5m'], high=plot_df['High_5m'], low=plot_df['Low_5m'], close=plot_df['Close_5m'], name='5m Price'), row=1, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_50_5m'], line=dict(color='yellow', width=2), name='EMA 50 (5m)'), row=1, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_100_5m'], line=dict(color='orange', width=2), name='EMA 100 (5m)'), row=1, col=1)
    
    bos_df = plot_df.dropna(subset=['BOS_Level'])
    if not bos_df.empty:
        fig.add_trace(go.Scatter(x=bos_df.index, y=bos_df['BOS_Level'], mode='lines', line=dict(color='cyan', dash='dash', width=2), name='BOS Level'), row=1, col=1)
        fig.add_trace(go.Scatter(x=bos_df.index, y=bos_df['BOS_Level'], mode='lines', line=dict(color='cyan', dash='dash', width=2), name='BOS Level (1m)'), row=2, col=1)
    
    # 2. 1m Chart
    fig.add_trace(go.Candlestick(x=plot_df.index, open=plot_df['Open'], high=plot_df['High'], low=plot_df['Low'], close=plot_df['Close'], name='1m Price'), row=2, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_12'], line=dict(color='blue', width=1.5), name='EMA 12 (1m)'), row=2, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA_26'], line=dict(color='red', width=1.5), name='EMA 26 (1m)'), row=2, col=1)
    
    fractal_highs = plot_df[plot_df['Is_Fractal_High'] == True]
    fractal_lows = plot_df[plot_df['Is_Fractal_Low'] == True]
    fig.add_trace(go.Scatter(x=fractal_highs.index, y=fractal_highs['High'], mode='markers', marker=dict(symbol='triangle-down', color='red', size=8), name='Fractal High'), row=2, col=1)
    fig.add_trace(go.Scatter(x=fractal_lows.index, y=fractal_lows['Low'], mode='markers', marker=dict(symbol='triangle-up', color='green', size=8), name='Fractal Low'), row=2, col=1)
    
    tp_color = "rgba(0, 255, 0, 0.2)"
    sl_color = "rgba(255, 0, 0, 0.2)"
        
    fig.add_shape(type="rect", x0=entry_time, y0=trade['Entry_Price'], x1=exit_time, y1=trade['TP'], line=dict(color="rgba(0,0,0,0)"), fillcolor=tp_color, row=2, col=1)
    fig.add_shape(type="rect", x0=entry_time, y0=trade['Entry_Price'], x1=exit_time, y1=trade['Initial_SL'], line=dict(color="rgba(0,0,0,0)"), fillcolor=sl_color, row=2, col=1)
    
    if trade['Reason'] == 'BE':
        fig.add_shape(type="line", x0=entry_time, y0=trade['Entry_Price'], x1=exit_time, y1=trade['Entry_Price'], line=dict(color="yellow", width=2, dash="dash"), row=2, col=1)
    
    # 3. Stochastics
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['Stoch_K'], line=dict(color='blue', width=1.5), name='%K'), row=3, col=1)
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['Stoch_D'], line=dict(color='orange', width=1.5), name='%D'), row=3, col=1)
    fig.add_hline(y=80, line_dash="dash", line_color="red", row=3, col=1)
    fig.add_hline(y=20, line_dash="dash", line_color="green", row=3, col=1)
    
    if trade['PnL'] > 0:
        result_text = "WIN"
    elif trade['PnL'] < 0:
        result_text = "LOSS"
    else:
        result_text = "BREAK-EVEN"
        
    fig.update_layout(title=f"Trade {idx} [{trade['Type']}] - {result_text} (PnL: {trade['PnL']:.2f})", xaxis_rangeslider_visible=False, template="plotly_dark", height=900)
    fig.write_html(f"chart_trade_{idx}.html")

print("Generated HTML charts successfully.")
