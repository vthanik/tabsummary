/* run_firth. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_firth;
  input time event a b c x @@;
datalines;
88 1 0 0 0 -0.0108241 134 1 0 0 1 0.82121 23 1 0 0 1 0.629332 71 1 0 0 0 -0.558834 7 0 0 0 0 1.52483 14 0 0 0 0 1.52897 58 1 0 0 0 -0.939034 141 1 0 0 1 0.524595 173 1 0 0 1 0.485027 26 1 0 0 0 0.73605 149 1 0 0 1 -0.946624 84 1 0 0 0 -1.56667 13 1 0 0 0 -1.57104 3 1 0 0 0 -0.860885 18 1 0 0 0 -1.0028 8 1 0 0 0 0.952366 4 1 0 1 0 0.0787135 77 0 0 1 0 -0.256796 18 1 0 0 0 -0.103178 8 1 0 0 0 1.8754 18 0 0 0 1 1.54485 31 1 0 0 1 -0.28902 42 1 0 0 0 0.167598 52 1 0 0 0 0.586099 38 0 0 0 0 0.259557 5 1 0 0 0 -1.19842 1 1 1 0 0 -0.896342 1 1 0 0 0 0.218933 66 0 0 0 1 0.833393 24 1 0 0 0 0.896083 306 1 0 0 1 1.36886 8 1 0 0 0 0.0403984 39 0 0 0 0 -0.796213 1 1 1 0 0 -0.559434 11 1 0 0 0 -1.33684 140 1 0 0 1 -0.471723 1 0 0 0 0 -0.0605093 41 1 0 0 0 0.813072 13 0 0 0 0 -0.60011 6 1 0 0 0 1.63469 8 1 0 0 0 -0.80794 16 1 0 0 0 -0.41698 70 1 0 0 0 -1.22374 10 0 0 0 0 0.248107 18 1 0 0 0 -1.45538 49 1 0 0 0 -0.734011 13 0 0 0 0 0.0138744 23 1 0 0 0 0.403364 115 1 0 0 1 1.48866 279 0 0 0 1 -0.463296 2 1 1 0 1 0.884749 15 1 0 0 0 0.486646 218 1 0 0 1 0.0845973
;
%start(run_firth)
%keep(FitStatistics GlobalTests ParameterEstimates ClparmPL CLoddsPL CLparmWald)
proc logistic data=run_firth;
  model event(event='1')=a b c x / firth clparm=both clodds=both ;
run;
%done()
%keep(FitStatistics GlobalTests ParameterEstimates ClparmPL CLoddsPL CLparmWald)
proc logistic data=run_firth;
  model event(event='1')=a b c x / firth clparm=both clodds=both gconv=1e-20 xconv=1e-13 maxiter=100 plconv=1e-10;
run;
%done(tight)
%show
