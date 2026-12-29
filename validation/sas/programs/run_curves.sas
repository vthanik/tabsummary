/* run_curves. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data ovarian_survival;
  input futime fustat age rx @@;
datalines;
59 1 72.3315 1 115 1 74.4932 1 156 1 66.4658 1 421 0 53.3644 2 431 1 50.3397 1 448 0 56.4301 1 464 1 56.937 2 475 1 59.8548 2 477 0 64.1753 1 563 1 55.1781 2 638 1 56.7562 1 744 0 50.1096 2 769 0 59.6301 2 770 0 57.0521 2 803 0 39.2712 1 855 0 43.1233 1 1040 0 38.8932 1 1106 0 44.6 1 1129 0 53.9068 2 1206 0 44.2055 2 1227 0 59.589 2 268 1 74.5041 1 329 1 43.137 1 353 1 63.2192 2 365 1 64.4247 2 377 0 58.3096 2
;
data lifetest_lung;
  length therapy $8 cell $8;
  input therapy cell n;
  do _i=1 to n;
  input days karnofsky months age prior @;
  died=(days>0);
  days=abs(days);
  output; end;
  input;
  drop n _i;
datalines;
standard squamous 15
72 60 7 69 0 411 70 5 64 1 228 60 3 38 0 126 60 9 63 1 118 70 11 65 1 10 20 5 49 0 82 40 10 69 1 110 80 29 68 0 314 50 18 43 0 -100 70 6 70 0 42 60 4 81 0 8 40 58 63 1 144 30 4 63 0 -25 80 9 52 1 11 70 11 48 1
standard small 30
30 60 3 61 0 384 60 9 42 0 4 40 2 35 0 54 80 4 63 1 13 60 4 56 0 -123 40 3 55 0 -97 60 5 67 0 153 60 14 63 1 59 30 2 65 0 117 80 3 46 0 16 30 4 53 1 151 50 12 69 0 22 60 4 68 0 56 80 12 43 1 21 40 2 55 1 18 20 15 42 0 139 80 2 64 0 20 30 5 65 0 31 75 3 65 0 52 70 2 55 0 287 60 25 66 1 18 30 4 60 0 51 60 1 67 0 122 80 28 53 0 27 60 8 62 0 54 70 1 67 0 7 50 7 72 0 63 50 11 48 0 392 40 4 68 0 10 40 23 67 1
standard adeno 9
8 20 19 61 1 92 70 10 60 0 35 40 6 62 0 117 80 2 38 0 132 80 5 50 0 12 50 4 63 1 162 80 5 64 0 3 30 3 43 0 95 80 4 34 0
standard large 15
177 50 16 66 1 162 80 5 62 0 216 50 15 52 0 553 70 2 47 0 278 60 12 63 0 12 40 12 68 1 260 80 5 45 0 200 80 12 41 1 156 70 2 66 0 -182 90 2 62 0 143 90 8 60 0 105 80 11 66 0 103 80 5 38 0 250 70 8 53 1 100 60 13 37 1
test squamous 20
999 90 12 54 1 112 80 6 60 0 -87 80 3 48 0 -231 50 8 52 1 242 50 1 70 0 991 70 7 50 1 111 70 3 62 0 1 20 21 65 1 587 60 3 58 0 389 90 2 62 0 33 30 6 64 0 25 20 36 63 0 357 70 13 58 0 467 90 2 64 0 201 80 28 52 1 1 50 7 35 0 30 70 11 63 0 44 60 13 70 1 283 90 2 51 0 15 50 13 40 1
test small 18
25 30 2 69 0 -103 70 22 36 1 21 20 4 71 0 13 30 2 62 0 87 60 2 60 0 2 40 36 44 1 20 30 9 54 1 7 20 11 66 0 24 60 8 49 0 99 70 3 72 0 8 80 2 68 0 99 85 4 62 0 61 70 2 71 0 25 70 2 70 0 95 70 1 61 0 80 50 17 71 0 51 30 87 59 1 29 40 8 67 0
test adeno 18
24 40 2 60 0 18 40 5 69 1 -83 99 3 57 0 31 80 3 39 0 51 60 5 62 0 90 60 22 50 1 52 60 3 43 0 73 60 3 70 0 8 50 5 66 0 36 70 8 61 0 48 10 4 81 0 7 40 4 58 0 140 70 3 63 0 186 90 3 60 0 84 80 4 62 1 19 50 10 42 0 45 40 3 69 0 80 40 4 63 0
test large 12
52 60 4 45 0 164 70 15 68 1 19 30 4 39 1 53 60 12 66 0 15 30 5 63 0 43 60 11 49 1 340 80 10 64 1 133 75 1 65 0 111 60 5 64 0 231 70 18 67 1 378 80 4 65 0 49 30 3 37 0
;
data lung_trend;
  set lifetest_lung;
  trend=1+(cell='small')+2*(cell='adeno');
run;
%start(run_curves,data=ovarian_survival)
%keep(ProductLimitEstimates Quartiles)
proc lifetest data=ovarian_survival conftype=loglog timelist=365 outsurv=_o;
  time futime*fustat(0);
  strata rx;
run;
%done(loglog)
data _p;
  set _o;
  where futime=365 or futime=431 or futime=464;
run;
%lines(_p,outsurv,loglog)
%keep(ProductLimitEstimates Quartiles)
proc lifetest data=ovarian_survival conftype=log timelist=365 outsurv=_o;
  time futime*fustat(0);
  strata rx;
run;
%done(log)
data _p;
  set _o;
  where futime=365 or futime=431 or futime=464;
run;
%lines(_p,outsurv,log)
%keep(ProductLimitEstimates Quartiles)
proc lifetest data=ovarian_survival conftype=linear timelist=365 outsurv=_o;
  time futime*fustat(0);
  strata rx;
run;
%done(linear)
data _p;
  set _o;
  where futime=365 or futime=431 or futime=464;
run;
%lines(_p,outsurv,linear)
%keep(ProductLimitEstimates Quartiles)
proc lifetest data=ovarian_survival conftype=asinsqrt timelist=365 outsurv=_o;
  time futime*fustat(0);
  strata rx;
run;
%done(asinsqrt)
data _p;
  set _o;
  where futime=365 or futime=431 or futime=464;
run;
%lines(_p,outsurv,asinsqrt)
%keep(ProductLimitEstimates Quartiles)
proc lifetest data=ovarian_survival conftype=logit timelist=365 outsurv=_o;
  time futime*fustat(0);
  strata rx;
run;
%done(logit)
data _p;
  set _o;
  where futime=365 or futime=431 or futime=464;
run;
%lines(_p,outsurv,logit)
%keep(TrendTests HomTests)
proc lifetest data=lung_trend;
  time days*died(0);
  strata trend / test=(logrank wilcoxon) trend;
run;
%done(trend)
%show
