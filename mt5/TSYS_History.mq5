//+------------------------------------------------------------------+
//| TSYS_History.mq5  - one-off SCRIPT (runs once, then stops).      |
//| Exports price history for backtesting to MQL5/Files/tsys/history/ |
//| PLACES NO TRADES and doesn't touch running EAs.                  |
//+------------------------------------------------------------------+
#property version "1.00"
#property script_show_inputs

input string Symbols = "XAUUSD,XAGUSD,EURUSD,GBPUSD,USDJPY,AUDUSD,USDCAD,USDCHF,NZDUSD,GBPJPY,EURJPY,US30,NAS100,SPX500,GER40,UK100,USOIL,BTCUSD,ETHUSD";
input string Suffix  = "";
input int    Years   = 2;

string Aliases[] = {"XAUUSD|XAUUSD;GOLD", "XAGUSD|XAGUSD;SILVER", "US30|US30;DJ30;WS30;US30Cash;DJI30",
                    "NAS100|NAS100;US100;USTEC;NDX100", "SPX500|SPX500;SP500;US500", "GER40|GER40;DE40;DAX40;GER30",
                    "UK100|UK100;FTSE100", "USOIL|XTIUSD;USOIL;WTI;USOUSD", "BTCUSD|BTCUSD", "ETHUSD|ETHUSD"};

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
   }
   return("");
}

void OnStart()
{
   FolderCreate("tsys");
   FolderCreate("tsys\\history");
   string names[];
   int n = StringSplit(Symbols, ',', names);
   ENUM_TIMEFRAMES tfs[] = {PERIOD_M15, PERIOD_H1};
   string tfName[] = {"M15", "H1"};
   datetime to = TimeCurrent();
   datetime from = to - (datetime)((long)Years * 365 * 24 * 3600);
   for(int i = 0; i < n; i++)
   {
      StringTrimLeft(names[i]);
      StringTrimRight(names[i]);
      string s = Resolve(names[i]);
      if(s == "")
      {
         Print("TSYS_History: ", names[i], " NOT FOUND");
         continue;
      }
      SymbolSelect(s, true);
      for(int t = 0; t < 2; t++)
      {
         MqlRates r[];
         int got = -1;
         for(int attempt = 0; attempt < 10 && got <= 0; attempt++)   // MT5 may need a moment to download history
         {
            got = CopyRates(s, tfs[t], from, to, r);
            if(got <= 0)
               Sleep(1000);
         }
         if(got <= 0)
         {
            Print("TSYS_History: ", names[i], " ", tfName[t], " no history (error ", GetLastError(), ")");
            continue;
         }
         string fn = "tsys\\history\\" + names[i] + "_" + tfName[t] + ".csv";
         int h = FileOpen(fn, FILE_WRITE | FILE_TXT | FILE_ANSI);
         if(h == INVALID_HANDLE)
            continue;
         int dg = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
         FileWriteString(h, "time,open,high,low,close,tick_volume,spread,real_volume\n");
         for(int j = 0; j < got - 1; j++)                           // skip the last (still forming) bar
            FileWriteString(h, IntegerToString((long)r[j].time) + "," + DoubleToString(r[j].open, dg) + "," +
                            DoubleToString(r[j].high, dg) + "," + DoubleToString(r[j].low, dg) + "," +
                            DoubleToString(r[j].close, dg) + "," + IntegerToString(r[j].tick_volume) + "," +
                            IntegerToString(r[j].spread) + "," + IntegerToString(r[j].real_volume) + "\n");
         FileClose(h);
         Print("TSYS_History: ", names[i], " ", tfName[t], " ", got - 1, " bars from ",
               TimeToString(r[0].time, TIME_DATE), " to ", TimeToString(r[got - 2].time, TIME_DATE));
      }
   }
   Print("TSYS_History: done.");
}
//+------------------------------------------------------------------+
