/* logistic_pairs. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data logistic_pairs;
  do pair=1 to 63;
  do outcome=1,0;
  input gall hyper @@;
  output; end; end;
datalines;
0 0 0 0 0 0 0 0 0 1 0 1 0 0 1 0 1 0 0 1 0 1 0 0 1 0 0 0 1 1 0 1 0 0 0 0 0 0 0 0 1 0 0 0 0 0 0 1 1 0 0 1 1 0 1 0 1 0 0 1 0 1 0 0 0 0 1 1 0 0 1 1 0 0 0 1 0 1 0 0
0 0 1 1 0 1 0 1 0 1 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1 0 0 1 0 0 0 1 1 0 0 0 0 1 0 0 0 1 0 0 0 1 0 0 0 1 0 0 0 0 0 0 1 1 1 1 0 0 0 1 0 1 0 0 0 1 0 1 0 1 0 1 0 1 0 0
0 0 0 0 0 1 1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 0 0 0 1 1 0 0 0 1 0 0 0 0 0 0 0 1 0 1 0 0 0 0 0 1 0 1 0 1 0 0 0 1 0 0 1 0 0 0 0 0 0 0 1 1 1 0 0 0 0 0 0 0 0 0 1 1 0 0
1 0 1 0 0 1 0 0 1 0 0 0
;
%start(logistic_pairs)
%keep(ParameterEstimates GlobalTests OddsRatios)
proc logistic data=logistic_pairs;
  strata pair;
  model outcome(event='1')=gall / ;
run;
%done()
%keep(ParameterEstimates GlobalTests OddsRatios)
proc logistic data=logistic_pairs;
  strata pair;
  model outcome(event='1')=gall / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%keep(ExactParmEst ExactOddsRatio ExactTests)
proc logistic data=logistic_pairs exactonly;
  strata pair;
  model outcome(event='1')=gall;
  exact gall / estimate=both;
run;
%done(exact)
%show
