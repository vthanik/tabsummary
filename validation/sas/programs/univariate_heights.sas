/* univariate_heights. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data univariate_heights;
  input height @@;
datalines;
64.1 60.9 64.1 64.7 66.7 65.0 63.7 67.4 64.9 63.7 64.0 67.5 62.8 63.9 65.9 62.3 64.1 60.6 68.6 68.6 63.7 63.0 64.7 68.2 66.7 62.8 64.0 64.1 62.1 62.9
62.7 60.9 61.6 64.6 65.7 66.6 66.7 66.0 68.5 64.4 60.5 63.0 60.0 61.6 64.3 60.2 63.5 64.7 66.0 65.1 63.6 62.0 63.6 65.8 66.0 65.4 63.5 66.3 66.2 67.5
65.8 63.1 65.8 64.4 64.0 64.9 65.7 61.0 64.1 65.5 68.6 66.6 65.7 65.1 70.0
;
%start(univariate_heights)
%keep(BasicIntervals TestsForLocation Quantiles)
proc univariate data=univariate_heights mu0=66 cibasic;
  var height;
run;
%done()
%keep(BasicIntervals Quantiles)
proc univariate data=univariate_heights cibasic(alpha=0.1) cipctldf(alpha=0.1);
  var height;
run;
%done(alpha 0.1)
%show
