/* dobson_poisson. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data dobson_poisson;
  input counts outcome treatment @@;
datalines;
18 1 1 17 2 1 15 3 1 20 1 2 10 2 2 20 3 2 25 1 3 13 2 3 12 3 3
;
%start(dobson_poisson)
%keep(ParameterEstimates ModelFit ModelANOVA)
proc genmod data=dobson_poisson;
  class outcome(ref='1') treatment(ref='1') / param=ref;
  model counts=outcome treatment / dist=poisson type3 ;
run;
%done()
%keep(ParameterEstimates ModelFit ModelANOVA)
proc genmod data=dobson_poisson;
  class outcome(ref='1') treatment(ref='1') / param=ref;
  model counts=outcome treatment / dist=poisson type3 converge=1e-12;
run;
%done(tight)
%keep(ParameterEstimates ModelFit ModelANOVA)
proc genmod data=dobson_poisson;
  class outcome(ref='1') treatment(ref='1') / param=ref;
  model counts=outcome treatment / dist=poisson type3 scale=pearson converge=1e-12;
run;
%done(pearson)
%show
