/* genmod_drug. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data genmod_drug;
  input drug $ x events n @@;
datalines;
A .1 1 10 A .23 2 12 A .67 1 9 B .2 3 13 B .3 4 15 B .45 5 16 B .78 5 13 C .04 0 10 C .15 0 11 C .56 1 12 C .7 2 12 D .34 5 10 D .6 5 9 D .7 8 10 E .2 12 20 E .34 15 20 E .56 13 15 E .8 17 20
;
%start(genmod_drug)
%keep(ParameterEstimates ModelFit)
proc genmod data=genmod_drug;
  class drug;
  model events/n=drug x / dist=bin link=logit lrci ;
run;
%done()
%keep(ParameterEstimates ModelFit)
proc genmod data=genmod_drug;
  class drug;
  model events/n=drug x / dist=bin link=logit lrci converge=1e-12 ciconv=1e-10;
run;
%done(tight)
%show
