//+------------------------------------------------------------------+
//| TSYS_Data.mq5                                                    |
//| Exports prices for the trading system. PLACES NO TRADES.         |
//| Writes to MQL5/Files/tsys/:                                      |
//|   <SYMBOL>_<TF>.csv  last closed bars (when a new bar closes)    |
//|   quotes.csv         bid/ask/spread for every symbol (every 5s)  |
//|   specs.csv          contract size, lot limits, tick value        |
//+------------------------------------------------------------------+
#property version "1.00"

input string Symbols  = "XAUUSD,XAGUSD,EURUSD,GBPUSD,USDJPY,AUDUSD,USDCAD,USDCHF,NZDUSD,GBPJPY,EURJPY,US30,NAS100,SPX500,GER40,UK100,USOIL,BTCUSD,ETHUSD";
input string Suffix   = "";      // broker suffix, if any
input int    BarsOut  = 300;     // closed bars written per file
input int    TimerSec = 5;

string canon[];                  // names the Python side uses
string broker[];                 // the broker's real symbol names ("" = not found)
ENUM_TIMEFRAMES tfs[] = {PERIOD_M15, PERIOD_H1};
string tfName[]       = {"M15", "H1"};
datetime lastBar[];

string Aliases[] = {"XAUUSD|XAUUSD;GOLD", "XAGUSD|XAGUSD;SILVER", "US30|US30;DJ30;WS30;US30Cash;DJI30",
                    "NAS100|NAS100;US100;USTEC;NDX100", "SPX500|SPX500;SP500;US500", "GER40|GER40;DE40;DAX40;GER30",
                    "UK100|UK100;FTSE100", "USOIL|XTIUSD;USOIL;WTI;USOUSD", "BTCUSD|BTCUSD", "ETHUSD|ETHUSD"};

//+------------------------------------------------------------------+
string FuzzySymbol(string c)
{
   if(StringLen(c) < 4)
      return("");
   string cu = c;
   StringToUpper(cu);
   string best = "";
   int total = SymbolsTotal(false);
   for(int i = 0; i < total; i++)
   {
      string nm = SymbolName(i, false);
      string nu = nm;
      StringToUpper(nu);
      if(StringFind(nu, cu) != 0 || StringLen(nm) > StringLen(c) + 6)
         continue;
      if(best == "" || StringLen(nm) < StringLen(best))
         best = nm;
   }
   return(best);
}

string Resolve(string name)
{
   string cands = name;
   for(int i = 0; i < ArraySize(Aliases); i++)
      if(StringFind(Aliases[i], name + "|") == 0)
         cands = StringSubstr(Aliases[i], StringLen(name) + 1);
   string c[];
   int n = StringSplit(cands, ';', c);
   for(int i = 0; i < n; i++)
   {
      bool custom = false;
      if(SymbolExist(c[i] + Suffix, custom))
         return(c[i] + Suffix);
      if(SymbolExist(c[i], custom))
         return(c[i]);
      string f = FuzzySymbol(c[i]);
      if(f != "")
         return(f);
   }
   return("");
}

bool WriteAtomic(string name, string &lines[])
{
   string tmp = "tsys\\" + name + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return(false);
   for(int i = 0; i < ArraySize(lines); i++)
      FileWriteString(h, lines[i] + "\n");
   FileClose(h);
   return(FileMove(tmp, 0, "tsys\\" + name, FILE_REWRITE));
}

//+------------------------------------------------------------------+
void WriteSpecs()
{
   string lines[];
   ArrayResize(lines, 1);
   lines[0] = "symbol,broker_symbol,contract_size,volume_min,volume_step,volume_max,digits,point,tick_value,tick_size,currency_profit,currency_base";
   for(int i = 0; i < ArraySize(canon); i++)
   {
      if(broker[i] == "")
         continue;
      string s = broker[i];
      int k = ArraySize(lines);
      ArrayResize(lines, k + 1);
      lines[k] = canon[i] + "," + s + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_TRADE_CONTRACT_SIZE), 4) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_VOLUME_MIN), 4) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_VOLUME_STEP), 4) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_VOLUME_MAX), 4) + "," +
                 IntegerToString(SymbolInfoInteger(s, SYMBOL_DIGITS)) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_POINT), 10) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_TRADE_TICK_VALUE), 10) + "," +
                 DoubleToString(SymbolInfoDouble(s, SYMBOL_TRADE_TICK_SIZE), 10) + "," +
                 SymbolInfoString(s, SYMBOL_CURRENCY_PROFIT) + "," + SymbolInfoString(s, SYMBOL_CURRENCY_BASE);
   }
   WriteAtomic("specs.csv", lines);
}

void WriteQuotes()
{
   string lines[];
   ArrayResize(lines, 1);
   long offset = (long)(TimeTradeServer() - TimeGMT());
   lines[0] = "symbol,bid,ask,spread_points,server_time,gmt_offset,written_gmt";
   for(int i = 0; i < ArraySize(canon); i++)
   {
      if(broker[i] == "")
         continue;
      MqlTick tk;
      if(!SymbolInfoTick(broker[i], tk) || tk.bid <= 0)
         continue;
      double pt = SymbolInfoDouble(broker[i], SYMBOL_POINT);
      int dg = (int)SymbolInfoInteger(broker[i], SYMBOL_DIGITS);
      int k = ArraySize(lines);
      ArrayResize(lines, k + 1);
      lines[k] = canon[i] + "," + DoubleToString(tk.bid, dg) + "," + DoubleToString(tk.ask, dg) + "," +
                 DoubleToString(pt > 0 ? (tk.ask - tk.bid) / pt : 0, 1) + "," + IntegerToString((long)tk.time) + "," +
                 IntegerToString(offset) + "," + IntegerToString((long)TimeGMT());
   }
   WriteAtomic("quotes.csv", lines);
}

void WriteBars()
{
   int ntf = ArraySize(tfs);
   for(int i = 0; i < ArraySize(canon); i++)
   {
      if(broker[i] == "")
         continue;
      for(int t = 0; t < ntf; t++)
      {
         MqlRates r[];
         int got = CopyRates(broker[i], tfs[t], 1, BarsOut, r);      // from shift 1 = closed bars only, oldest first
         if(got <= 0)
            continue;
         int slot = i * ntf + t;
         if(r[got - 1].time == lastBar[slot])
            continue;                                              // no new closed bar
         string lines[];
         ArrayResize(lines, got + 1);
         lines[0] = "time,open,high,low,close,tick_volume,spread,real_volume";
         int dg = (int)SymbolInfoInteger(broker[i], SYMBOL_DIGITS);
         for(int j = 0; j < got; j++)
            lines[j + 1] = IntegerToString((long)r[j].time) + "," + DoubleToString(r[j].open, dg) + "," +
                           DoubleToString(r[j].high, dg) + "," + DoubleToString(r[j].low, dg) + "," +
                           DoubleToString(r[j].close, dg) + "," + IntegerToString(r[j].tick_volume) + "," +
                           IntegerToString(r[j].spread) + "," + IntegerToString(r[j].real_volume);
         if(WriteAtomic(canon[i] + "_" + tfName[t] + ".csv", lines))
            lastBar[slot] = r[got - 1].time;
      }
   }
}

//+------------------------------------------------------------------+
int OnInit()
{
   FolderCreate("tsys");
   int n = StringSplit(Symbols, ',', canon);
   ArrayResize(broker, n);
   ArrayResize(lastBar, n * ArraySize(tfs));
   ArrayInitialize(lastBar, 0);
   for(int i = 0; i < n; i++)
   {
      StringTrimLeft(canon[i]);
      StringTrimRight(canon[i]);
      broker[i] = Resolve(canon[i]);
      if(broker[i] != "")
         SymbolSelect(broker[i], true);
      Print("TSYS_Data: ", canon[i], " -> ", (broker[i] == "" ? "NOT FOUND" : broker[i]));
   }
   WriteSpecs();
   EventSetTimer(TimerSec);
   Print("TSYS_Data v1.00 running. Export only - places no trades.");
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); }

void OnTimer()
{
   static datetime lastSpecs = 0;
   WriteQuotes();
   WriteBars();
   if(TimeLocal() - lastSpecs > 3600)
   {
      WriteSpecs();
      lastSpecs = TimeLocal();
   }
}
//+------------------------------------------------------------------+
