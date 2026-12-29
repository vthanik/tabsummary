/* logistic_ingots. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data logistic_ingots;
  input heat soak events n @@;
datalines;
7 1.0 0 10 14 1.0 0 31 27 1.0 1 56 51 1.0 3 13 7 1.7 0 17 14 1.7 0 43 27 1.7 4 44 51 1.7 0 1 7 2.2 0 7 14 2.2 2 33 27 2.2 0 21 51 2.2 0 1 7 2.8 0 12 14 2.8 0 31 27 2.8 1 22 51 4.0 0 1 7 4.0 0 9 14 4.0 0 19 27 4.0 1 16
;
%start(logistic_ingots)
%keep(ParameterEstimates FitStatistics)
proc logistic data=logistic_ingots;
  model events/n=heat soak heat*soak / ;
run;
%done()
%keep(ParameterEstimates FitStatistics)
proc logistic data=logistic_ingots;
  model events/n=heat soak heat*soak / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%show
