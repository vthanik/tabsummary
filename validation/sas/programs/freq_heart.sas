/* freq_heart. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_heart;
  do exposure=1,0;
  do response=1,0;
  input count @@;
  output; end; end;
datalines;
11 4 2 6
;
%start(freq_heart)
%keep(ChiSq FishersExact PearsonChiSq RelativeRisks OddsRatioCLs OddsRatioExactCL ExactOddsRatio)
proc freq data=freq_heart order=data;
  tables exposure*response / chisq relrisk;
  exact pchi or;
  weight count;
run;
%done()
%show
