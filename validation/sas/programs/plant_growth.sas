/* plant_growth. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data plant_growth;
  do group='ctrl','trt1','trt2';
  do i=1 to 10;
  input weight @@;
  output; end; end;
  drop i;
datalines;
4.17 5.58 5.18 6.11 4.5 4.61 5.17 4.53 5.33 5.14 4.81 4.17 4.41 3.59 5.87 3.83 6.03 4.89 4.32 4.69 6.31 5.12 5.54 5.5 5.37 5.29 4.92 6.15 5.8 5.26
;
%start(plant_growth)
%keep(OverallANOVA LSMeans LSMeanCL LSMeanDiffCL Diff)
proc glm data=plant_growth;
  class group;
  model weight=group;
  lsmeans group / adjust=tukey cl pdiff;
run;
quit;
%done()
%keep(LSMeans LSMeanDiffCL)
proc glm data=plant_growth;
  class group;
  model weight=group;
  lsmeans group / adjust=dunnett cl pdiff=control('ctrl');
run;
quit;
%done(dunnett)
data _q;
  q=probmc('range',.,.95,27,3);
  p=1-probmc('range',3.506426,.,27,3);
  label q='q' p='p';
run;
%lines(_q,PROBMC,studentized range)
%show
