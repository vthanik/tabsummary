/* genmod_insurance. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data genmod_insurance;
  length car $6;
  input policies claims car age @@;
  ln=log(policies);
datalines;
500 42 small 1 1200 37 medium 1 100 1 large 1 400 101 small 2 500 73 medium 2 300 14 large 2
;
%start(genmod_insurance)
%keep(ParameterEstimates ModelFit)
proc genmod data=genmod_insurance;
  class car age;
  model claims=car age / dist=poisson link=log offset=ln ;
run;
%done()
%keep(ParameterEstimates ModelFit)
proc genmod data=genmod_insurance;
  class car age;
  model claims=car age / dist=poisson link=log offset=ln converge=1e-12;
run;
%done(tight)
%show
