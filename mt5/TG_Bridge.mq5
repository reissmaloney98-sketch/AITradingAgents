//+------------------------------------------------------------------+
//| TG_Bridge.mq5                                                    |
//| Reads signal commands written by tg_bridge.py and trades them.   |
//| v1.32: NO automatic stop-loss moves (auto-breakeven removed).   |
//|        The SL only changes on an explicit Telegram instruction.  |
//| v1.31: any instrument, wrong-instrument guards, no double-open,  |
//|        heartbeat so the bot can see the EA is alive.             |
//+------------------------------------------------------------------+
#property version "1.32"
#include <Trade\Trade.mqh>

input double RiskPct      = 0.5;       // % of balance risked per signal
input string Suffix       = "";        // broker symbol suffix, e.g. "+" or ".r"
input double MaxDriftPct  = 0.1;       // skip if price moved this % from stated entry
input int    MaxPositions = 6;         // max open positions from this EA
input int    DeviationPts = 30;        // max slippage in points
input bool   AllowLive    = false;     // must be true to run on a live account
input long   Magic        = 26112026;
input int    SingleTP     = 2;         // if only one trade fits, aim for this TP (1 = TP1, 2 = TP2...)
input double MaxLossPct   = 20;        // skip a signal if even the smallest lot would risk more than this % of balance
input double MaxSLDistPct = 10;        // skip if the SL is further than this % from price (wrong instrument / typo guard)
input double MaxMovePct   = 15;        // ignore a "move SL/TP" that lands further than this % from price

CTrade trade;

//+------------------------------------------------------------------+
int OnInit()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO && !AllowLive)
   {
      Print("TG_Bridge: live account detected. Set AllowLive = true to run.");
      return(INIT_FAILED);
   }
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      Print("TG_Bridge WARNING: not a hedging account. Multiple TPs will merge into one position.");
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED))
      Print("TG_Bridge WARNING: Algo Trading is OFF in the toolbar. Trades will fail until it's on.");

   trade.SetExpertMagicNumber((ulong)Magic);
   trade.SetDeviationInPoints(DeviationPts);

   string old[];
   int n = ListCommands(old);
   for(int i = 0; i < n; i++)
      FileDelete(old[i]);
   if(n > 0)
      Print("TG_Bridge: deleted ", n, " stale command(s) from before start.");

   Heartbeat();
   ReportSymbols();
   EventSetMillisecondTimer(250);
   Print("TG_Bridge v1.32 running on ", AccountInfoString(ACCOUNT_SERVER), ". Waiting for signals...");
   Print("TG_Bridge v1.32: stop loss is NEVER moved automatically - only by an explicit Telegram instruction.");
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); }

//+------------------------------------------------------------------+
// Touch a small file every few seconds so tg_bridge.py can tell the EA is alive.
void Heartbeat()
{
   static datetime last = 0;
   datetime now = TimeLocal();
   if(now - last < 5)
      return;
   last = now;
   int h = FileOpen("tg_alive.txt", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h != INVALID_HANDLE)
   {
      FileWriteString(h, TimeToString(now, TIME_DATE | TIME_SECONDS));
      FileClose(h);
   }
}

//+------------------------------------------------------------------+
// Prints which broker symbol each common instrument resolves to (see the Experts tab after attaching).
void ReportSymbols()
{
   string groups[] = {"XAUUSD;GOLD", "XAGUSD;SILVER", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "NZDUSD", "USDCAD", "USDCHF",
                      "GBPJPY", "EURJPY", "XTIUSD;USOIL;WTI", "XBRUSD;UKOIL;BRENT", "US30;DJ30;WS30", "NAS100;US100;USTEC",
                      "SPX500;SP500;US500", "GER40;DE40;DAX40", "UK100;FTSE100", "JP225;JPN225;NI225", "BTCUSD", "ETHUSD"};
   for(int i = 0; i < ArraySize(groups); i++)
   {
      string r = ResolveSymbol(groups[i]);
      Print("SYMBOL CHECK ", groups[i], " -> ", (r == "" ? "NOT FOUND on this broker" : r));
   }
}

//+------------------------------------------------------------------+
int ListCommands(string &names[])
{
   ArrayResize(names, 0);
   string f;
   long h = FileFindFirst("tg_cmd_*.txt", f);
   if(h == INVALID_HANDLE)
      return(0);
   do
   {
      int k = ArraySize(names);
      ArrayResize(names, k + 1);
      names[k] = f;
   }
   while(FileFindNext(h, f));
   FileFindClose(h);

   int n = ArraySize(names);           // sort oldest first (names start with a timestamp)
   for(int i = 0; i < n - 1; i++)
      for(int j = 0; j < n - 1 - i; j++)
         if(StringCompare(names[j], names[j + 1]) > 0)
         {
            string t = names[j];
            names[j] = names[j + 1];
            names[j + 1] = t;
         }
   return(n);
}

void OnTimer()
{
   Heartbeat();
   string names[];
   int n = ListCommands(names);
   for(int i = 0; i < n; i++)
   {
      int fh = FileOpen(names[i], FILE_READ | FILE_TXT | FILE_ANSI);
      if(fh == INVALID_HANDLE)
         continue;
      string line = FileReadString(fh);
      FileClose(fh);
      FileDelete(names[i]);
      Print("CMD: ", line);
      Process(line);
   }
}

//+------------------------------------------------------------------+
void Process(string line)
{
   string p[];
   int n = StringSplit(line, '|', p);
   if(n < 2)
      return;
   if(p[0] == "OPEN" && n >= 6)
      OpenSignal(p[1], p[2], p[3], p[4], p[5], (n >= 7 ? p[6] : ""));
   else if(p[0] == "CLOSE")
      ForTag(p[1], 0, 0);
   else if(p[0] == "BE")
      ForTag(p[1], 1, 0);
   else if(p[0] == "SL" && n >= 3)
      ForTag(p[1], 2, StringToDouble(p[2]));
   else if(p[0] == "TP" && n >= 3)
      ForTag(p[1], 3, StringToDouble(p[2]));
}

// Last resort when the exact name isn't on this broker: a tradable symbol that STARTS with the name
// (e.g. US30 -> US30.cash). Shortest match wins.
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
      if(StringFind(nu, cu) != 0)
         continue;
      if(StringLen(nm) > StringLen(c) + 6)
         continue;
      long mode = SymbolInfoInteger(nm, SYMBOL_TRADE_MODE);
      if(mode == SYMBOL_TRADE_MODE_DISABLED || mode == SYMBOL_TRADE_MODE_CLOSEONLY)
         continue;
      if(best == "" || StringLen(nm) < StringLen(best))
         best = nm;
   }
   return(best);
}

string ResolveSymbol(string cands)
{
   string c[];
   int n = StringSplit(cands, ';', c);
   for(int i = 0; i < n; i++)
   {
      if(c[i] == "")
         continue;
      string tries[2];
      tries[0] = c[i] + Suffix;
      tries[1] = c[i];
      for(int j = 0; j < 2; j++)
      {
         bool custom = false;
         if(SymbolExist(tries[j], custom))
         {
            SymbolSelect(tries[j], true);
            return(tries[j]);
         }
      }
      string f = FuzzySymbol(c[i]);
      if(f != "")
      {
         SymbolSelect(f, true);
         return(f);
      }
   }
   return("");
}

int CountMine()
{
   int c = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t > 0 && PositionGetInteger(POSITION_MAGIC) == Magic)
         c++;
   }
   return(c);
}

int VolDigits(double step)
{
   int d = 0;
   while(d < 8 && MathAbs(step * MathPow(10, d) - MathRound(step * MathPow(10, d))) > 1e-9)
      d++;
   return(d);
}

//+------------------------------------------------------------------+
void OpenSignal(string mid, string dir, string cands, string slS, string tpsS, string numsS)
{
   if(GlobalVariableCheck("tgopen_" + mid))
   {
      Print("SKIP: signal ", mid, " was already opened once - not opening it again.");
      return;
   }
   string sym = ResolveSymbol(cands);
   if(sym == "")
   {
      Print("SKIP: symbol not found among ", cands, ". Check the Suffix input.");
      return;
   }
   long tmode = SymbolInfoInteger(sym, SYMBOL_TRADE_MODE);
   if(tmode == SYMBOL_TRADE_MODE_DISABLED || tmode == SYMBOL_TRADE_MODE_CLOSEONLY)
   {
      Print("SKIP: trading is not allowed on ", sym);
      return;
   }
   if(CountMine() >= MaxPositions)
   {
      Print("SKIP: max positions reached");
      return;
   }

   bool buy = (dir == "BUY");
   MqlTick tk;
   if(!SymbolInfoTick(sym, tk) || tk.ask <= 0)
   {
      Print("SKIP: no price for ", sym);
      return;
   }
   double price = buy ? tk.ask : tk.bid;
   int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double sl = NormalizeDouble(StringToDouble(slS), dg);

   if(price <= 0 || MathAbs(sl - price) / price * 100.0 > MaxSLDistPct)
   {
      PrintFormat("SKIP: SL %.5f is far from %s price %.5f - looks like the wrong instrument or a typo", sl, sym, price);
      return;
   }

   string t[];
   int nt = StringSplit(tpsS, ';', t);
   if(nt < 1)
   {
      Print("SKIP: no TP");
      return;
   }
   double tps[];
   ArrayResize(tps, nt);
   for(int i = 0; i < nt; i++)
   {
      tps[i] = NormalizeDouble(StringToDouble(t[i]), dg);
      if(buy ? (tps[i] <= price) : (tps[i] >= price))
      {
         PrintFormat("SKIP: TP %.5f is on the wrong side of price %.5f", tps[i], price);
         return;
      }
      if(MathAbs(tps[i] - price) / price * 100.0 > MaxSLDistPct * 3.0)
      {
         PrintFormat("SKIP: TP %.5f is far from %s price %.5f - looks like the wrong instrument or a typo", tps[i], sym, price);
         return;
      }
   }
   if(buy ? (sl >= price) : (sl <= price))
   {
      PrintFormat("SKIP: SL %.5f is on the wrong side of price %.5f", sl, price);
      return;
   }

   string nm[];
   int nn = StringSplit(numsS, ';', nm);
   for(int i = 0; i < nn; i++)
   {
      double v = StringToDouble(nm[i]);
      if(v <= 0 || MathAbs(v - price) / price >= 0.2)
         continue;
      if(MathAbs(v - price) / price * 100.0 > MaxDriftPct)
      {
         PrintFormat("SKIP: price %.5f too far from entry %.5f", price, v);
         return;
      }
      break;
   }

   double loss = 0;
   if(!OrderCalcProfit(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, sym, 1.0, price, sl, loss) || loss >= 0)
   {
      Print("SKIP: couldn't calculate risk");
      return;
   }
   double risk  = AccountInfoDouble(ACCOUNT_BALANCE) * RiskPct / 100.0;
   double total = risk / MathAbs(loss);
   double step  = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
   double vmin  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
   double vmax  = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);

   // order TPs nearest first (TP1, TP2, ...)
   for(int a = 0; a < nt - 1; a++)
      for(int b = 0; b < nt - 1 - a; b++)
         if(MathAbs(tps[b] - price) > MathAbs(tps[b + 1] - price))
         {
            double x = tps[b];
            tps[b] = tps[b + 1];
            tps[b + 1] = x;
         }

   double balance = AccountInfoDouble(ACCOUNT_BALANCE);
   if(MathAbs(loss) * vmin > balance * MaxLossPct / 100.0)
   {
      PrintFormat("SKIP: even %.2f lots would risk %.2f (%.0f%% of balance), above MaxLossPct %.0f%%",
                  vmin, MathAbs(loss) * vmin, MathAbs(loss) * vmin / balance * 100.0, MaxLossPct);
      return;
   }

   int use = nt;
   double per = MathFloor(total / nt / step) * step;
   if(per < vmin)
   {
      per = MathFloor(total / step) * step;
      use = 1;
   }
   if(per < vmin)
   {
      PrintFormat("NOTE: risk %% gives less than the minimum lot. Using %.2f lots (risk %.2f).", vmin, MathAbs(loss) * vmin);
      per = vmin;
   }
   per = NormalizeDouble(MathMin(per, vmax), VolDigits(step));

   // only open as many positions as free margin allows
   double margin = 0;
   if(OrderCalcMargin(buy ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, sym, per, price, margin) && margin > 0)
   {
      int fit = (int)MathFloor(AccountInfoDouble(ACCOUNT_MARGIN_FREE) * 0.9 / margin);
      if(fit < 1)
      {
         PrintFormat("SKIP: not enough free margin (need %.2f, free %.2f)", margin, AccountInfoDouble(ACCOUNT_MARGIN_FREE));
         return;
      }
      if(fit < use)
         use = fit;
   }

   // which TPs the positions aim for
   double useTps[];
   ArrayResize(useTps, use);
   if(use == 1)
      useTps[0] = tps[MathMax(0, MathMin(SingleTP, nt) - 1)];
   else
      for(int k = 0; k < use; k++)
         useTps[k] = tps[k];
   if(use < nt)
      PrintFormat("NOTE: opening %d position(s) instead of %d (balance/margin). Aiming for TP %.5f.", use, nt, useTps[use - 1]);

   double tp1 = tps[0];
   for(int i = 1; i < nt; i++)
      tp1 = buy ? MathMin(tp1, tps[i]) : MathMax(tp1, tps[i]);
   GlobalVariableSet("tgtp1_" + mid, tp1);

   trade.SetTypeFillingBySymbol(sym);
   string cm = "tg|" + mid;
   int opened = 0;
   for(int i = 0; i < use; i++)
   {
      bool ok = false;
      for(int attempt = 0; attempt < 3 && !ok; attempt++)
      {
         ok = buy ? trade.Buy(per, sym, 0, sl, useTps[i], cm)
                  : trade.Sell(per, sym, 0, sl, useTps[i], cm);
         uint rc = trade.ResultRetcode();
         if(ok || (rc != TRADE_RETCODE_REQUOTE && rc != TRADE_RETCODE_PRICE_CHANGED &&
                   rc != TRADE_RETCODE_PRICE_OFF && rc != TRADE_RETCODE_TIMEOUT))
            break;
         Sleep(200);
      }
      if(!ok && trade.ResultRetcode() == TRADE_RETCODE_CLIENT_DISABLES_AT)
         Print("FAILED: Algo Trading is switched OFF. Click the Algo Trading button so it turns green.");
      if(!ok && trade.ResultRetcode() == TRADE_RETCODE_MARKET_CLOSED)
         Print("FAILED: market is closed for ", sym);
      if(ok)
         opened++;
      if(ok && trade.ResultOrder() > 0)
         GlobalVariableSet("tg_" + (string)trade.ResultOrder(), (double)StringToInteger(mid));
      PrintFormat("%s %s %.2f lots SL %.5f TP %.5f -> %s (code %u)",
                  dir, sym, per, sl, useTps[i], ok ? "OK" : "FAILED", trade.ResultRetcode());
   }
   if(opened > 0)
      GlobalVariableSet("tgopen_" + mid, (double)TimeCurrent());
}


//+------------------------------------------------------------------+
// action: 0 = close, 1 = breakeven, 2 = move SL, 3 = move TP
// This is the ONLY place a stop loss is changed, and it only runs for a command that tg_bridge.py wrote after an
// explicit Telegram instruction. Only positions with this EA's magic number AND linked to that signal are touched.
void ForTag(string mid, int action, double newSl)
{
   string cm = "tg|" + mid;
   long midNum = StringToInteger(mid);
   int done = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetInteger(POSITION_MAGIC) != Magic)
         continue;
      string gv = "tg_" + (string)PositionGetInteger(POSITION_IDENTIFIER);
      bool linked = (PositionGetString(POSITION_COMMENT) == cm) ||
                    (GlobalVariableCheck(gv) && (long)GlobalVariableGet(gv) == midNum);
      if(!linked)
         continue;

      string sym = PositionGetString(POSITION_SYMBOL);
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      double tp = PositionGetDouble(POSITION_TP);

      if(action == 2 || action == 3)
      {
         double refPrice = SymbolInfoDouble(sym, SYMBOL_BID);
         if(newSl <= 0 || refPrice <= 0 || MathAbs(newSl - refPrice) / refPrice * 100.0 > MaxMovePct)
         {
            PrintFormat("SKIP: new level %.5f is too far from %s price %.5f - ignoring (wrong instrument?)", newSl, sym, refPrice);
            done++;
            continue;
         }
      }

      bool ok = false;
      string what = "";
      if(action == 0)
      {
         ok = trade.PositionClose(tk);
         what = "CLOSE";
      }
      else if(action == 1)
      {
         ok = trade.PositionModify(tk, PositionGetDouble(POSITION_PRICE_OPEN), tp);
         what = "BREAKEVEN";
      }
      else if(action == 2)
      {
         ok = trade.PositionModify(tk, NormalizeDouble(newSl, dg), tp);
         what = "MOVE SL";
      }
      else
      {
         ok = trade.PositionModify(tk, PositionGetDouble(POSITION_SL), NormalizeDouble(newSl, dg));
         what = "MOVE TP";
      }
      PrintFormat("%s #%I64u -> %s (code %u)", what, tk, ok ? "OK" : "FAILED", trade.ResultRetcode());
      done++;
   }
   if(done == 0)
      Print("SKIP: no open trades linked to message ", mid);
}
//+------------------------------------------------------------------+
