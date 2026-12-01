//+------------------------------------------------------------------+
//| TSYS_M1.mq5 - one-off SCRIPT: exports 1-minute history for the   |
//| signal replay to MQL5/Files/tsys/history/<SYMBOL>_M1.csv.        |
//| PLACES NO TRADES and doesn't touch running EAs.                  |
//+------------------------------------------------------------------+
#property version "1.00"
#property script_show_inputs

input string Symbols = "XAUUSD,XAGUSD,US30,NAS100,USOIL,EURUSD,GBPUSD,USDJPY,BTCUSD";
input string Suffix  = "";
input int    Months  = 12;

string Aliases[] = {"XAUUSD|XAUUSD;GOLD", "XAGUSD|XAGUSD;SILVER", "US30|US30;DJ30;WS30;US30Cash;DJI30",
                    "NAS100|NAS100;US100;USTEC;NDX100", "USOIL|XTIUSD;USOIL;WTI;USOUSD", "BTCUSD|BTCUSD"};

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
   datetime to = TimeCurrent();
   datetime from = to - (datetime)((long)Months * 31 * 24 * 3600);
   for(int i = 0; i < n; i++)
   {
      StringTrimLeft(names[i]);
      StringTrimRight(names[i]);
      string s = Resolve(names[i]);
      if(s == "")
      {
         Print("TSYS_M1: ", names[i], " NOT FOUND");
         continue;
      }
      SymbolSelect(s, true);
      MqlRates r[];
      int got = -1;
      for(int attempt = 0; attempt < 20 && got <= 0; attempt++)      // MT5 may need time to download 1-minute history
      {
         got = CopyRates(s, PERIOD_M1, from, to, r);
         if(got <= 0)
            Sleep(1500);
      }
      if(got <= 1)
      {
         Print("TSYS_M1: ", names[i], " no 1-minute history (error ", GetLastError(), ")");
         continue;
      }
      int h = FileOpen("tsys\\history\\" + names[i] + "_M1.csv", FILE_WRITE | FILE_TXT | FILE_ANSI);
      if(h == INVALID_HANDLE)
         continue;
      int dg = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
      FileWriteString(h, "time,open,high,low,close,tick_volume,spread,real_volume\n");
      for(int j = 0; j < got - 1; j++)
         FileWriteString(h, IntegerToString((long)r[j].time) + "," + DoubleToString(r[j].open, dg) + "," +
                         DoubleToString(r[j].high, dg) + "," + DoubleToString(r[j].low, dg) + "," +
                         DoubleToString(r[j].close, dg) + "," + IntegerToString(r[j].tick_volume) + "," +
                         IntegerToString(r[j].spread) + "," + IntegerToString(r[j].real_volume) + "\n");
      FileClose(h);
      Print("TSYS_M1: ", names[i], " ", got - 1, " one-minute bars from ", TimeToString(r[0].time, TIME_DATE),
            " to ", TimeToString(r[got - 2].time, TIME_DATE));
   }
   Print("TSYS_M1: done.");
}
//+------------------------------------------------------------------+
