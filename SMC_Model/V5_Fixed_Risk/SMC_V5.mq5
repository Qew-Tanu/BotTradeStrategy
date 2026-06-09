//+------------------------------------------------------------------+
//|                                                       SMC_V4.mq5 |
//|                               Antigravity / DeepMind AI Assistant|
//+------------------------------------------------------------------+
#property copyright "SMC V4 Fractal Trailing"
#property version   "1.00"

#include <Trade\Trade.mqh>
CTrade trade;

//--- Input parameters
input double   InpRiskAmount  = 1000.0;       // Fixed Risk Amount (USD)
input int      InpFractalBars = 3;            // Fractal N (Left/Right Bars)
input int      InpStartHour   = 9;            // Killzone Start Hour (Broker Time)
input int      InpEndHour     = 19;           // Killzone End Hour (Broker Time)
input int      InpEmaPeriod   = 50;           // EMA Period (for M15)
input double   InpSpreadPoints = 200;         // Spread addition for SL (Points)
input double   InpMaxRiskPoints = 5000;       // Max Risk in Points (OB Size Filter)

//--- Global Variables
int emaHandle;
double emaBuffer[];

double lastSwingHighM5 = 0;
double lastSwingLowM5 = 0;

double activeObHigh = 0;
double activeObLow = 0;
int activeObType = 0; // 1 = Buy, -1 = Sell, 0 = None

datetime lastM5Bar = 0;
datetime lastM1BarEntry = 0;

//+------------------------------------------------------------------+
//| Expert initialization function                                   |
//+------------------------------------------------------------------+
int OnInit()
  {
   emaHandle = iMA(_Symbol, PERIOD_M15, InpEmaPeriod, 0, MODE_EMA, PRICE_CLOSE);
   if(emaHandle == INVALID_HANDLE)
     {
      Print("Failed to create EMA handle");
      return(INIT_FAILED);
     }
   ArraySetAsSeries(emaBuffer, true);
   
   trade.SetExpertMagicNumber(1337);
   return(INIT_SUCCEEDED);
  }

//+------------------------------------------------------------------+
//| Helper to get M15 EMA                                            |
//+------------------------------------------------------------------+
double GetEmaM15()
  {
   if(CopyBuffer(emaHandle, 0, 0, 1, emaBuffer) <= 0) return 0;
   return emaBuffer[0];
  }

//+------------------------------------------------------------------+
//| Expert tick function                                             |
//+------------------------------------------------------------------+
void OnTick()
  {
   // 1. Manage Trailing Stop on every tick using M1 structure
   ManageTrailingStop();
   
   // 2. Process M5 Market Structure only when a new M5 candle opens
   datetime currentM5Bar = iTime(_Symbol, PERIOD_M5, 0);
   if(currentM5Bar != lastM5Bar)
     {
      ProcessM5Structure();
      lastM5Bar = currentM5Bar;
     }
     
   // 3. Execution Logic (On New M1 Bar, wait for candle close to confirm rejection)
   datetime currentM1Bar = iTime(_Symbol, PERIOD_M1, 0);
   if(currentM1Bar != lastM1BarEntry)
     {
      CheckEntryOnNewBar();
      lastM1BarEntry = currentM1Bar;
     }
  }

//+------------------------------------------------------------------+
//| Process M5 Market Structure & OB                                 |
//+------------------------------------------------------------------+
void ProcessM5Structure()
  {
   int N = InpFractalBars;
   
   double highArr[];
   double lowArr[];
   double closeArr[];
   ArraySetAsSeries(highArr, true);
   ArraySetAsSeries(lowArr, true);
   ArraySetAsSeries(closeArr, true);
   
   if(CopyHigh(_Symbol, PERIOD_M5, 0, 100, highArr) <= 0) return;
   if(CopyLow(_Symbol, PERIOD_M5, 0, 100, lowArr) <= 0) return;
   if(CopyClose(_Symbol, PERIOD_M5, 0, 100, closeArr) <= 0) return;
   
   // Detect New Swing High at index N+1
   bool isSwingHigh = true;
   double centerHigh = highArr[N+1];
   for(int i=1; i<=N*2+1; i++)
     {
      if(i == N+1) continue;
      if(highArr[i] >= centerHigh) { isSwingHigh = false; break; }
     }
   if(isSwingHigh) lastSwingHighM5 = centerHigh;
     
   // Detect New Swing Low at index N+1
   bool isSwingLow = true;
   double centerLow = lowArr[N+1];
   for(int i=1; i<=N*2+1; i++)
     {
      if(i == N+1) continue;
      if(lowArr[i] <= centerLow) { isSwingLow = false; break; }
     }
   if(isSwingLow) lastSwingLowM5 = centerLow;
     
   // Check for BOS
   double currentClose = closeArr[1]; // Latest completed M5 candle
   double ema15 = GetEmaM15();
   
   // Invalidate OB if trend shifts (EMA filter)
   if(activeObType == 1 && currentClose < ema15) activeObType = 0;
   if(activeObType == -1 && currentClose > ema15) activeObType = 0;
   
   // Bullish BOS
   if(lastSwingHighM5 > 0 && currentClose > lastSwingHighM5)
     {
      if(currentClose > ema15) // HTF Alignment
        {
         int lowestIdx = 1;
         double lowestVal = lowArr[1];
         for(int i=2; i<=40; i++)
           {
            if(lowArr[i] < lowestVal) { lowestVal = lowArr[i]; lowestIdx = i; }
           }
           
         bool hasFvg = false;
         if(lowestIdx >= 3)
           {
            for(int i=2; i<=lowestIdx-1; i++)
              {
               if(lowArr[i-1] > highArr[i+1]) { hasFvg = true; break; }
              }
           }
           
         if(hasFvg)
           {
            activeObHigh = highArr[lowestIdx];
            activeObLow = lowArr[lowestIdx];
            activeObType = 1;
           }
        }
      lastSwingHighM5 = 0; // Reset
     }
     
   // Bearish BOS
   if(lastSwingLowM5 > 0 && currentClose < lastSwingLowM5)
     {
      if(currentClose < ema15) // HTF Alignment
        {
         int highestIdx = 1;
         double highestVal = highArr[1];
         for(int i=2; i<=40; i++)
           {
            if(highArr[i] > highestVal) { highestVal = highArr[i]; highestIdx = i; }
           }
           
         bool hasFvg = false;
         if(highestIdx >= 3)
           {
            for(int i=2; i<=highestIdx-1; i++)
              {
               if(highArr[i-1] < lowArr[i+1]) { hasFvg = true; break; }
              }
           }
           
         if(hasFvg)
           {
            activeObHigh = highArr[highestIdx];
            activeObLow = lowArr[highestIdx];
            activeObType = -1;
           }
        }
      lastSwingLowM5 = 0; // Reset
     }
  }

//+------------------------------------------------------------------+
//| Check Entry Condition (Runs on M1 Bar Open)                      |
//+------------------------------------------------------------------+
void CheckEntryOnNewBar()
  {
   if(activeObType == 0) return;
   if(PositionsTotal() > 0) return; // Only 1 trade at a time
   
   // Check Session Killzone
   MqlDateTime dt;
   TimeCurrent(dt);
   if(dt.hour < InpStartHour || dt.hour >= InpEndHour) return;
   
   double currentAsk = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double currentBid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double currentEma = GetEmaM15();
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   
   double lowArr[];
   double highArr[];
   ArraySetAsSeries(lowArr, true);
   ArraySetAsSeries(highArr, true);
   if(CopyLow(_Symbol, PERIOD_M1, 0, 3, lowArr) <= 0) return;
   if(CopyHigh(_Symbol, PERIOD_M1, 0, 3, highArr) <= 0) return;
   
   double low_1 = lowArr[1];   // Low of the last closed M1 candle
   double high_1 = highArr[1]; // High of the last closed M1 candle
   
   if(activeObType == 1) // Buy Setup
     {
      if(low_1 <= activeObHigh) // M1 candle dipped into OB
        {
         if(currentAsk > currentEma) // Final check at entry
           {
            double sl = activeObLow - (InpSpreadPoints * point);
            double riskPoints = (currentAsk - sl) / point;
            if(riskPoints > 0 && riskPoints <= InpMaxRiskPoints)
              {
               double sl_distance = MathAbs(currentAsk - sl);
               double tick_value = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
               double tick_size = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
               double risk_per_lot = (sl_distance / tick_size) * tick_value;
               double lot = InpRiskAmount / risk_per_lot;
               
               double lotStep = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
               lot = MathFloor(lot / lotStep) * lotStep;
               if(lot < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)) lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
               if(lot > SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)) lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
               
               trade.Buy(lot, _Symbol, currentAsk, sl, 0, "SMC V5 Buy");
               activeObType = 0; // Mitigated
              }
           }
        }
     }
   else if(activeObType == -1) // Sell Setup
     {
      if(high_1 >= activeObLow) // M1 candle spiked into OB
        {
         if(currentBid < currentEma)
           {
            double sl = activeObHigh + (InpSpreadPoints * point);
            double riskPoints = (sl - currentBid) / point;
            if(riskPoints > 0 && riskPoints <= InpMaxRiskPoints)
              {
               double sl_distance = MathAbs(sl - currentBid);
               double tick_value = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
               double tick_size = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
               double risk_per_lot = (sl_distance / tick_size) * tick_value;
               double lot = InpRiskAmount / risk_per_lot;
               
               double lotStep = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
               lot = MathFloor(lot / lotStep) * lotStep;
               if(lot < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)) lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
               if(lot > SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)) lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
               
               trade.Sell(lot, _Symbol, currentBid, sl, 0, "SMC V5 Sell");
               activeObType = 0; // Mitigated
              }
           }
        }
     }
  }

//+------------------------------------------------------------------+
//| M1 Fractal Trailing Stop                                         |
//+------------------------------------------------------------------+
void ManageTrailingStop()
  {
   if(PositionsTotal() == 0) return;
   
   int N = InpFractalBars;
   double highArr[];
   double lowArr[];
   ArraySetAsSeries(highArr, true);
   ArraySetAsSeries(lowArr, true);
   
   if(CopyHigh(_Symbol, PERIOD_M1, 0, 20, highArr) <= 0) return;
   if(CopyLow(_Symbol, PERIOD_M1, 0, 20, lowArr) <= 0) return;
   
   for(int i=0; i<PositionsTotal(); i++)
     {
      ulong ticket = PositionGetTicket(i);
      if(PositionGetInteger(POSITION_MAGIC) != 1337) continue;
      
      long type = PositionGetInteger(POSITION_TYPE);
      double currentSl = PositionGetDouble(POSITION_SL);
      double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
      
      if(type == POSITION_TYPE_BUY)
        {
         // Find latest valid M1 Swing Low (Fractal Low)
         for(int j=N+1; j<15; j++)
           {
            bool isSwingLow = true;
            double centerLow = lowArr[j];
            for(int k=j-N; k<=j+N; k++)
              {
               if(k == j) continue;
               if(lowArr[k] <= centerLow) { isSwingLow = false; break; }
              }
              
            if(isSwingLow)
              {
               double newSl = centerLow - (InpSpreadPoints * point);
               // Trailing SL must strictly move upwards
               if(newSl > currentSl && newSl < SymbolInfoDouble(_Symbol, SYMBOL_BID))
                 {
                  trade.PositionModify(ticket, newSl, 0);
                 }
               break; 
              }
           }
        }
      else if(type == POSITION_TYPE_SELL)
        {
         // Find latest valid M1 Swing High (Fractal High)
         for(int j=N+1; j<15; j++)
           {
            bool isSwingHigh = true;
            double centerHigh = highArr[j];
            for(int k=j-N; k<=j+N; k++)
              {
               if(k == j) continue;
               if(highArr[k] >= centerHigh) { isSwingHigh = false; break; }
              }
              
            if(isSwingHigh)
              {
               double newSl = centerHigh + (InpSpreadPoints * point);
               // Trailing SL must strictly move downwards
               if((currentSl == 0 || newSl < currentSl) && newSl > SymbolInfoDouble(_Symbol, SYMBOL_ASK))
                 {
                  trade.PositionModify(ticket, newSl, 0);
                 }
               break;
              }
           }
        }
     }
  }
//+------------------------------------------------------------------+
