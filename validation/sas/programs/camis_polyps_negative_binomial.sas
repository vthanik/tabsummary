/* camis_polyps_negative_binomial. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_polyps_poisson;
  length treatment $7;
  input polyps treatment $ age @@;
datalines;
63 placebo 20 2 drug 16 28 placebo 18 17 drug 22 61 placebo 13 1 drug 23 7 placebo 34 15 placebo 50 44 placebo 19 25 drug 17 3 drug 23 28 placebo 22 10 placebo 30 40 placebo 27 33 drug 23 46 placebo 22 50 placebo 34 3 drug 23 1 drug 22 4 drug 42
;
data camis_polyps_negative_binomial;
  set camis_polyps_poisson;
run;
%start(camis_polyps_negative_binomial)
%keep(ParameterEstimates LSMeans ModelFit)
proc genmod data=camis_polyps_negative_binomial;
  class treatment;
  model polyps=treatment age / dist=negbin link=log ;
  lsmeans treatment / cl;
run;
%done()
%keep(ParameterEstimates LSMeans ModelFit)
proc genmod data=camis_polyps_negative_binomial;
  class treatment;
  model polyps=treatment age / dist=negbin link=log converge=1e-12;
  lsmeans treatment / cl;
run;
%done(tight)
%keep(ParameterEstimates)
proc glimmix data=camis_polyps_negative_binomial;
  class treatment(ref='placebo');
  model polyps=treatment age / dist=negbin link=log solution cl ddfm=none;
  nloptions gconv=1e-14 fconv=0 absgconv=1e-11 maxiter=200 technique=newrap;
run;
%done(glimmix)
%show
