/* run_emax. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_emax;
  do dose=0,5,10,25,50,100,200;
  do i=1 to 12;
  input resp @@;
  output; end; end;
  drop i;
datalines;
-0.11 1.88 0.49 1.68 1.76 -0.87 0.49 -1.03 3.49 1.02 2.99 0.53 3.33 2.96 1.7 0.55 2.23 0.62 0.11 1.91 2.39 1.85 5.23 0.37 3.64 -1.43 0.85 0.54 5.5 1.53 2.72 0.54 -0.41 4.33 2.91 2.38 4.49 3.01 5.47 2.9 6.92 7.7 5.06 2.89 5.04 6.68 4.95 7.73 6.53 8.81 7.6 8.19 11.21 6.44 9.07 6.5 7.58 9.93 13.32 6.93 14.28 10.89 10.58 8.8 9.57 11.79 10.56 7.95 7.59 11.82 10.27 11.61 12.71 6.66 13.67 10.55 9.46 6.27 9.64 14.84 11.88 12.43 11.87 7.98
;
%start(run_emax)
%keep(ANOVA ParameterEstimates EstSummary)
proc nlin data=run_emax;
  parms e0=1 emax=12 ed50=30;
  model resp=e0+emax*dose/(ed50+dose);
run;
%done()
%keep(ANOVA ParameterEstimates EstSummary)
proc nlin data=run_emax converge=1e-12 maxiter=500;
  parms e0=1 emax=12 ed50=30;
  model resp=e0+emax*dose/(ed50+dose);
run;
%done(tight)
%keep(ParameterEstimates EstSummary)
proc nlin data=run_emax converge=1e-10 maxiter=500;
  parms e0=1 emax=12 ed50=30 h=1;
  if dose=0 then model resp=e0;
  else model resp=e0+emax*dose**h/(ed50**h+dose**h);
run;
%done(hill)
%show
