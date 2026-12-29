/* mianalyze_fitness. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data mianalyze_fitness;
  input variable $ estimate between within;
  do k=1 to 25;
  e=estimate+(k-13)*sqrt(between/(1300/24));
  s=sqrt(within);
  _Imputation_=k;
  output; end;
  keep variable e s _Imputation_;
datalines;
oxygen 47.084579 0.026098 0.925531
runtime 10.549499 0.002938 0.068197
runpulse 171.388418 0.598494 3.345356
;
%start(mianalyze_fitness)
proc sort data=mianalyze_fitness out=_m;
  by variable _Imputation_;
run;
%keep(VarianceInfo ParameterEstimates)
proc mianalyze data=_m edf=30;
  by variable;
  modeleffects e;
  stderr s;
run;
%done()
%keep(VarianceInfo ParameterEstimates)
proc mianalyze data=_m(where=(variable='oxygen')) edf=30;
  modeleffects e;
  stderr s;
run;
%done(oxygen)
%keep(VarianceInfo ParameterEstimates)
proc mianalyze data=_m(where=(variable='runtime')) edf=30;
  modeleffects e;
  stderr s;
run;
%done(run time)
%keep(VarianceInfo ParameterEstimates)
proc mianalyze data=_m(where=(variable='runpulse')) edf=30;
  modeleffects e;
  stderr s;
run;
%done(run pulse)
%show
