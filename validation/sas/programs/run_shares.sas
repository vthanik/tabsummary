/* run_shares. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_shares;
  do arm=1 to 2;
  do event=1,0;
  input count @@;
  output; end; end;
datalines;
56 14 48 32
;
%start(run_shares)
%keep(ChiSq FishersExact PdiffCLs BarnardsTest OddsRatioCLs RelativeRiskCLs RiskDiffCol1)
proc freq data=run_shares order=data;
  weight count;
  tables arm*event / riskdiff(cl=(ac ha mn newcombe newcombe(correct) wald wald(correct))) relrisk(cl=(wald waldmodified lr score exact)) or(cl=(wald waldmodified lr score exact midp)) chisq;
  exact barnard riskdiff or relrisk;
run;
%done()
%keep(PdiffNoninf PdiffEquiv PdiffEquivTest)
proc freq data=run_shares order=data;
  weight count;
  tables arm*event / riskdiff(noninf margin=0.1 method=fm) riskdiff(equiv margin=0.3 method=wald);
run;
%done(margins)
%show
