/* camis_two_shares. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_two_shares;
  length group $7 answer $3;
  do group='active','placebo';
  do answer='yes','no';
  input count @@;
  output; end; end;
datalines;
36 118 12 65
;
%start(camis_two_shares)
%keep(RiskDiffCol1 PdiffCLs RelRiskCLs OddsRatioCLs RelativeRisks ChiSq)
proc freq data=camis_two_shares order=data;
  tables group*answer / chisq riskdiff(cl=(wald wald(correct) ac ha mn mn(correct=no) newcombe newcombe(correct) exact)) relrisk(cl=(wald score score(correct=no) lr)) oddsratio(cl=(wald exact midp score score(correct=no) lr));
  exact riskdiff(method=score) or;
  weight count;
run;
%done()
%keep(PdiffCLs)
proc freq data=camis_two_shares order=data;
  tables group*answer / riskdiff(cl=(mn(correct=no)));
  weight count;
run;
%done(mee)
%keep(PdiffCLs)
proc freq data=camis_two_shares order=data;
  tables group*answer / riskdiff(cl=(wald(correct) newcombe(correct)));
  weight count;
run;
%done(corrected)
%keep(RelRiskCLs OddsRatioCLs)
proc freq data=camis_two_shares order=data;
  tables group*answer / relrisk(cl=(score(correct=no))) oddsratio(cl=(score(correct=no)));
  weight count;
run;
%done(score without correction)
%keep(RelativeRiskCLs)
proc freq data=camis_two_shares order=data;
  weight count;
  tables group*answer / relrisk(cl=(wald score score(correct=no) lr));
run;
%done(relative risk)
%keep(RelativeRiskCLs)
proc freq data=camis_two_shares order=data;
  weight count;
  tables group*answer / relrisk(cl=(score(correct=no)));
run;
%done(relative risk koopman)
%keep(PdiffCLs)
proc freq data=camis_two_shares order=data;
  weight count;
  tables group*answer / riskdiff(cl=(mn newcombe));
run;
%done(difference)
%keep(RelativeRiskCLs)
proc freq data=camis_two_shares order=data;
  weight count;
  tables group*answer / relrisk(cl=(score));
run;
%done(score)
%show
