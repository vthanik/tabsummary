/* npar1way_exact. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data npar1way_exact;
  input stimulant time @@;
datalines;
1 1.94 1 1.94 1 2.92 1 2.92 1 2.92 1 2.92 1 3.27 1 3.27 1 3.27 1 3.27 1 3.70 1 3.70 1 3.74 2 3.27 2 3.27 2 3.27 2 3.70 2 3.70 2 3.74
;
%start(npar1way_exact)
%keep(WilcoxonScores WilcoxonTest KruskalWallisTest)
proc npar1way data=npar1way_exact wilcoxon correct=no;
  class stimulant;
  var time;
  exact wilcoxon;
run;
%done()
%show
