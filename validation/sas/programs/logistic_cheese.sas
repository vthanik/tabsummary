/* logistic_cheese. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data logistic_cheese;
  do additive=1 to 4;
  do taste=1 to 9;
  input count @@;
  output; end; end;
datalines;
0 0 1 7 8 8 19 8 1 6 9 12 11 7 6 1 0 0 1 1 6 8 23 7 5 1 0 0 0 0 1 3 7 14 16 11
;
%start(logistic_cheese)
%keep(CumulativeModelTest FitStatistics GlobalTests ModelANOVA Type3 ParameterEstimates)
proc logistic data=logistic_cheese;
  freq count;
  class additive (param=ref ref='4');
  model taste=additive / ;
run;
%done()
%keep(CumulativeModelTest FitStatistics GlobalTests ModelANOVA Type3 ParameterEstimates)
proc logistic data=logistic_cheese;
  freq count;
  class additive (param=ref ref='4');
  model taste=additive / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%show
