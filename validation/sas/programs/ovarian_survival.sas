/* ovarian_survival. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ovarian_survival;
  input futime fustat age rx @@;
datalines;
59 1 72.3315 1 115 1 74.4932 1 156 1 66.4658 1 421 0 53.3644 2 431 1 50.3397 1 448 0 56.4301 1 464 1 56.937 2 475 1 59.8548 2 477 0 64.1753 1 563 1 55.1781 2 638 1 56.7562 1 744 0 50.1096 2 769 0 59.6301 2 770 0 57.0521 2 803 0 39.2712 1 855 0 43.1233 1 1040 0 38.8932 1 1106 0 44.6 1 1129 0 53.9068 2 1206 0 44.2055 2 1227 0 59.589 2 268 1 74.5041 1 329 1 43.137 1 353 1 63.2192 2 365 1 64.4247 2 377 0 58.3096 2
;
%start(ovarian_survival)
%keep(HomStats HomTests)
proc lifetest data=ovarian_survival;
  time futime*fustat(0);
  strata rx;
run;
%done()
%keep(ParameterEstimates)
proc phreg data=ovarian_survival;
  model futime*fustat(0)=rx age / ties=efron risklimits ;
run;
%done()
%keep(ParameterEstimates)
proc phreg data=ovarian_survival;
  model futime*fustat(0)=rx age / ties=efron risklimits gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%show
