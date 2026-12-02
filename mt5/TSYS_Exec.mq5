//+------------------------------------------------------------------+
//| TSYS_Exec.mq5 - execution EA for the multi-agent system          |
//| Reads approved orders from MQL5/Files/tsys/orders/ord_<id>.txt,   |
//| places them, writes tsys/results/res_<id>.txt, and exports        |
//| tsys/account.txt (equity + open positions) for reconciliation.    |
//| Runs on DEMO accounts. REFUSES a live (real-money) account unless |
//| you set the input AllowLive = true yourself (default false).      |
//| Copier isolation: the safety net skips TG_Bridge (CopierMagic) trades. |
//| 1.40: action=modify / action=close for the system's OWN positions |
//|       (never widens a stop), and tsys/positions.csv with comments. |
//+------------------------------------------------------------------+
#property version "1.40"
#include <Trade\Trade.mqh>

input bool   AllowLive    = false;   // false = demo only. true = ALSO allow a live (real-money) account
input long   Magic        = 26120001;
input double MaxLots      = 0.50;
input int    DeviationPts = 50;
input int    MaxAgeSec    = 120;     // order file older than this is refused
input double SafetySLPct  = 0.5;     // safety net: SL distance (% of open price) if a position has none
input double SafetyTPPct  = 1.0;     // safety net: TP distance (% of open price) if a position has none
input long   CopierMagic  = 26112026;  // magic of the Telegram copier (TG_Bridge): the safety net never touches these

CTrade trade;
datetime lastAcct = 0;
datetime lastDeals = 0;

bool IsDemo() { return((ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO); }
bool Allowed() { return(IsDemo() || AllowLive); }

int OnInit()
{
   if(!Allowed())
   {
      Print("TSYS_Exec: this is a LIVE account and AllowLive is false. Refusing to run.");
      return(INIT_FAILED);
   }
   FolderCreate("tsys");
   FolderCreate("tsys\\orders");
   FolderCreate("tsys\\results");
   trade.SetExpertMagicNumber(Magic);
   trade.SetDeviationInPoints(DeviationPts);
   EventSetMillisecondTimer(500);
   if(IsDemo())
      Print("TSYS_Exec: running on DEMO account ", AccountInfoInteger(ACCOUNT_LOGIN));
   else
      Print("TSYS_Exec: running on a LIVE account ", AccountInfoInteger(ACCOUNT_LOGIN), " - REAL MONEY");
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); }

string Val(string &lines[], int n, string key)
{
   for(int i = 0; i < n; i++)
      if(StringFind(lines[i], key + "=") == 0)
         return(StringSubstr(lines[i], StringLen(key) + 1));
   return("");
}

void WriteResult(string id, string status, ulong ticket, double price, string why)
{
   int h = FileOpen("tsys\\results\\res_" + id + ".txt", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, "id=" + id + "\nstatus=" + status + "\nticket=" + (string)ticket + "\nprice=" +
                   DoubleToString(price, 5) + "\nreason=" + why + "\ntime=" + (string)(long)TimeGMT() + "\n");
   FileClose(h);
}

void Process(string fname)
{
   int h = FileOpen("tsys\\orders\\" + fname, FILE_READ | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   string lines[];
   int n = 0;
   while(!FileIsEnding(h))
   {
      string l = FileReadString(h);
      StringTrimLeft(l); StringTrimRight(l);
      if(l == "") continue;
      ArrayResize(lines, n + 1);
      lines[n++] = l;
   }
   FileClose(h);

   string id   = Val(lines, n, "id");
   string sym  = Val(lines, n, "symbol");
   string side = Val(lines, n, "side");
   double lots = StringToDouble(Val(lines, n, "lots"));
   double sl   = StringToDouble(Val(lines, n, "sl"));
   double tp1  = StringToDouble(Val(lines, n, "tp1"));
   double tp2  = StringToDouble(Val(lines, n, "tp2"));
   long   ts   = (long)StringToInteger(Val(lines, n, "created"));

   if(id == "") { FileDelete("tsys\\orders\\" + fname); return; }
   string gv = "tsx_" + id;
   if(GlobalVariableCheck(gv))                       // duplicate: already handled
   {
      FileDelete("tsys\\orders\\" + fname);
      return;
   }
   GlobalVariableSet(gv, (double)TimeCurrent());     // mark first, so a crash can never double-place

   string action = Val(lines, n, "action");
   if(action == "modify" || action == "close")
   {
      Manage(id, action, lines, n, ts);
      FileDelete("tsys\\orders\\" + fname);
      return;
   }

   string why = "";
   bool buy = (side == "BUY");
   if(side != "BUY" && side != "SELL") why = "bad side";
   else if(!SymbolSelect(sym, true)) why = "unknown symbol " + sym;
   else if(sl <= 0) why = "no stop loss";
   else if(tp2 <= 0) why = "no take profit";
   else if(lots <= 0) why = "bad lots";
   else if(ts > 0 && (long)TimeGMT() - ts > MaxAgeSec) why = "order too old";
   if(why == "")
   {
      double px = buy ? SymbolInfoDouble(sym, SYMBOL_ASK) : SymbolInfoDouble(sym, SYMBOL_BID);
      if(px <= 0) why = "no price";
      else if(buy && !(sl < px && tp2 > px)) why = "SL/TP on wrong side";
      else if(!buy && !(sl > px && tp2 < px)) why = "SL/TP on wrong side";
      if(why == "")
      {
         double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
         double vmin = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
         double vmax = MathMin(SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX), MaxLots);
         lots = MathFloor(lots / step + 1e-9) * step;
         if(lots < vmin) why = "lots below minimum";
         if(lots > vmax) lots = vmax;
         int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
         if(why == "")
         {
            sl = NormalizeDouble(sl, dg);
            tp2 = NormalizeDouble(tp2, dg);
            bool ok = buy ? trade.Buy(lots, sym, 0, sl, tp2, "tsys " + id)
                          : trade.Sell(lots, sym, 0, sl, tp2, "tsys " + id);
            if(ok && trade.ResultRetcode() == TRADE_RETCODE_DONE)
            {
               ulong tk = trade.ResultOrder();
               if(tp1 > 0)
                  GlobalVariableSet("tsxtp1_" + sym + "_" + (string)trade.ResultDeal(), tp1);
               WriteResult(id, "OK", trade.ResultDeal(), trade.ResultPrice(), "");
               Print("TSYS_Exec: placed ", side, " ", sym, " ", lots, " id=", id);
            }
            else
               WriteResult(id, "REJECT", 0, 0, "broker: " + (string)trade.ResultRetcode() + " " + trade.ResultRetcodeDescription());
            FileDelete("tsys\\orders\\" + fname);
            return;
         }
      }
   }
   WriteResult(id, "REJECT", 0, 0, why);
   Print("TSYS_Exec: rejected ", id, ": ", why);
   FileDelete("tsys\\orders\\" + fname);
}

// 1.40: change or close one of OUR positions (magic number). A stop can only move in the position's favour.
void Manage(string id, string action, string &lines[], int n, long ts)
{
   ulong tk = (ulong)StringToInteger(Val(lines, n, "ticket"));
   string why = "";
   if(ts > 0 && (long)TimeGMT() - ts > MaxAgeSec) why = "order too old";
   else if(tk == 0 || !PositionSelectByTicket(tk)) why = "position not found";
   else if(PositionGetInteger(POSITION_MAGIC) != Magic) why = "not a position of this system";
   if(why == "")
   {
      string sym = PositionGetString(POSITION_SYMBOL);
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      bool buy = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY);
      if(action == "close")
      {
         if(trade.PositionClose(tk) && trade.ResultRetcode() == TRADE_RETCODE_DONE)
         {
            WriteResult(id, "OK", tk, trade.ResultPrice(), "closed");
            Print("TSYS_Exec: closed ", sym, " ticket ", tk, " id=", id);
            return;
         }
         why = "broker: " + (string)trade.ResultRetcode() + " " + trade.ResultRetcodeDescription();
      }
      else
      {
         double sl  = NormalizeDouble(StringToDouble(Val(lines, n, "sl")), dg);
         double tp  = NormalizeDouble(StringToDouble(Val(lines, n, "tp")), dg);
         double cur = PositionGetDouble(POSITION_SL);
         double px  = buy ? SymbolInfoDouble(sym, SYMBOL_BID) : SymbolInfoDouble(sym, SYMBOL_ASK);
         if(tp <= 0) tp = PositionGetDouble(POSITION_TP);
         if(sl <= 0) why = "no stop loss";
         else if(buy ? (sl >= px) : (sl <= px)) why = "stop on the wrong side of price";
         else if(cur > 0 && (buy ? (sl < cur) : (sl > cur))) why = "would widen the stop (not allowed)";
         else if(trade.PositionModify(tk, sl, tp))
         {
            WriteResult(id, "OK", tk, sl, "modified");
            Print("TSYS_Exec: modified ", sym, " ticket ", tk, " SL ", sl, " TP ", tp, " id=", id);
            return;
         }
         else why = "broker: " + (string)trade.ResultRetcode() + " " + trade.ResultRetcodeDescription();
      }
   }
   WriteResult(id, "REJECT", 0, 0, why);
   Print("TSYS_Exec: ", action, " rejected ", id, ": ", why);
}

// 1.40: our open positions WITH their comment and open time (UTC), so each agent can find its own trades.
void ExportPositions()
{
   int h = FileOpen("tsys\\positions.tmp", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   long off = (long)TimeCurrent() - (long)TimeGMT();
   FileWriteString(h, "ticket,symbol,side,lots,open,sl,tp,profit,comment,time\n");
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      string cm = PositionGetString(POSITION_COMMENT);
      StringReplace(cm, ",", ";");
      FileWriteString(h, (string)tk + "," + PositionGetString(POSITION_SYMBOL) + "," +
                      (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? "BUY" : "SELL") + "," +
                      DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + "," +
                      DoubleToString(PositionGetDouble(POSITION_PRICE_OPEN), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_SL), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_TP), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_PROFIT), 2) + "," + cm + "," +
                      (string)((long)PositionGetInteger(POSITION_TIME) - off) + "\n");
   }
   FileClose(h);
   FileMove("tsys\\positions.tmp", 0, "tsys\\positions.csv", FILE_REWRITE);
}

void Breakeven()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      ulong deal = 0;
      // find the tp1 marker created for this position's opening deal
      HistorySelectByPosition(tk);
      if(HistoryDealsTotal() > 0) deal = HistoryDealGetTicket(0);
      string key = "tsxtp1_" + sym + "_" + (string)deal;
      if(!GlobalVariableCheck(key)) continue;
      double tp1 = GlobalVariableGet(key);
      bool buy = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY);
      double px = buy ? SymbolInfoDouble(sym, SYMBOL_BID) : SymbolInfoDouble(sym, SYMBOL_ASK);
      bool hit = buy ? (px >= tp1) : (px <= tp1);
      if(!hit) continue;
      double op = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl = PositionGetDouble(POSITION_SL);
      bool better = buy ? (sl < op) : (sl > op || sl == 0);
      if(better && trade.PositionModify(tk, op, PositionGetDouble(POSITION_TP)))
         Print("TSYS_Exec: breakeven set on ", sym, " ticket ", tk);
      GlobalVariableDel(key);
   }
}

void ExportAccount()
{
   int h = FileOpen("tsys\\account.txt", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, "time=" + (string)(long)TimeGMT() + "\nlogin=" + (string)AccountInfoInteger(ACCOUNT_LOGIN) +
                   "\ndemo=" + (IsDemo() ? "1" : "0") +
                   "\nlive_allowed=" + (AllowLive ? "1" : "0") + "\nea_version=1.40" +
                   "\nbalance=" + DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2) +
                   "\nequity=" + DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2) +
                   "\ncurrency=" + AccountInfoString(ACCOUNT_CURRENCY) + "\n");
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      FileWriteString(h, "pos=" + (string)tk + "," + PositionGetString(POSITION_SYMBOL) + "," +
                      (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? "BUY" : "SELL") + "," +
                      DoubleToString(PositionGetDouble(POSITION_VOLUME), 2) + "," +
                      DoubleToString(PositionGetDouble(POSITION_PRICE_OPEN), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_SL), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_TP), 5) + "," +
                      DoubleToString(PositionGetDouble(POSITION_PROFIT), 2) + "\n");
   }
   FileClose(h);
}


// Every closed/open deal of the last 7 days, so the dashboard can say who placed each trade (comment tsys... = our system).
void ExportDeals()
{
   datetime to = TimeCurrent();
   if(!HistorySelect(to - 7 * 86400, to + 60))
      return;
   int h = FileOpen("tsys\\deals.csv", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE)
      return;
   long off = (long)TimeGMT() - (long)TimeCurrent();
   FileWriteString(h, "time,ticket,position,symbol,type,entry,volume,price,profit,comment\n");
   int n = HistoryDealsTotal();
   for(int i = 0; i < n; i++)
   {
      ulong t = HistoryDealGetTicket(i);
      if(t == 0) continue;
      long ty = HistoryDealGetInteger(t, DEAL_TYPE);
      if(ty != DEAL_TYPE_BUY && ty != DEAL_TYPE_SELL) continue;
      string cm = HistoryDealGetString(t, DEAL_COMMENT);
      StringReplace(cm, ",", ";");
      double pl = HistoryDealGetDouble(t, DEAL_PROFIT) + HistoryDealGetDouble(t, DEAL_COMMISSION) + HistoryDealGetDouble(t, DEAL_SWAP);
      FileWriteString(h, (string)((long)HistoryDealGetInteger(t, DEAL_TIME) + off) + "," + (string)t + "," +
                      (string)HistoryDealGetInteger(t, DEAL_POSITION_ID) + "," + HistoryDealGetString(t, DEAL_SYMBOL) + "," +
                      (ty == DEAL_TYPE_BUY ? "BUY" : "SELL") + "," +
                      (HistoryDealGetInteger(t, DEAL_ENTRY) == DEAL_ENTRY_IN ? "IN" : "OUT") + "," +
                      DoubleToString(HistoryDealGetDouble(t, DEAL_VOLUME), 2) + "," +
                      DoubleToString(HistoryDealGetDouble(t, DEAL_PRICE), 5) + "," + DoubleToString(pl, 2) + "," + cm + "\n");
   }
   FileClose(h);
}

// Safety net: any open position (any magic, incl. manual) missing SL or TP gets protective levels
void SafetyNet()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(CopierMagic != 0 && PositionGetInteger(POSITION_MAGIC) == CopierMagic) continue;   // copier trades belong to TG_Bridge
      double sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      if(sl > 0 && tp > 0) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      bool buy = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY);
      double op = PositionGetDouble(POSITION_PRICE_OPEN);
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      double minDist = (SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) + 10) * pt;
      double bid = SymbolInfoDouble(sym, SYMBOL_BID), ask = SymbolInfoDouble(sym, SYMBOL_ASK);
      double slD = MathMax(op * SafetySLPct / 100.0, minDist), tpD = MathMax(op * SafetyTPPct / 100.0, minDist);
      double nsl = sl, ntp = tp;
      if(sl <= 0) nsl = NormalizeDouble(buy ? MathMin(op - slD, bid - minDist) : MathMax(op + slD, ask + minDist), dg);
      if(tp <= 0) ntp = NormalizeDouble(buy ? MathMax(op + tpD, bid + minDist) : MathMin(op - tpD, ask - minDist), dg);
      if(trade.PositionModify(tk, nsl, ntp))
         Print("TSYS_Exec SAFETY NET: set SL ", nsl, " TP ", ntp, " on ", sym, " ticket ", tk);
      else
         Print("TSYS_Exec SAFETY NET FAILED ticket ", tk, " err ", GetLastError());
   }
}

void OnTimer()
{
   if(!Allowed()) return;
   string name;
   long fh = FileFindFirst("tsys\\orders\\ord_*.txt", name);
   if(fh != INVALID_HANDLE)
   {
      string todo[];
      int k = 0;
      do { ArrayResize(todo, k + 1); todo[k++] = name; } while(FileFindNext(fh, name));
      FileFindClose(fh);
      for(int i = 0; i < k; i++) Process(todo[i]);
   }
   Breakeven();
   SafetyNet();
   if(TimeLocal() - lastAcct >= 5) { ExportAccount(); ExportPositions(); lastAcct = TimeLocal(); }
   if(TimeLocal() - lastDeals >= 10) { ExportDeals(); lastDeals = TimeLocal(); }
}
//+------------------------------------------------------------------+
