/* lifetest_competing. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data lifetest_competing;
  input disease status n;
  do _i=1 to n;
  input days @;
  output; end;
  input;
  drop n _i;
datalines;
1 0 14
2081 1602 1496 1462 1433 1377 1330 996 226 1199 1111 530 1182 1167
1 1 12
383 104 609 662 230 129 74 122 192 109 55 110
1 2 12
418 276 172 487 194 526 122 86 466 1 107 332
2 0 29
2569 2506 2409 2218 1857 1829 1562 1470 1363 1030 860 1258 2246 1870 1799 1709 1674 1568 1527 1324 957 932 847 848 1850 1843 1535 1447 1384
2 1 9
421 748 486 272 381 248 211 219 606
2 2 16
414 2204 1063 481 105 641 390 288 79 48 1074 10 53 80 35 704
3 0 11
2640 2430 2252 2140 2133 1238 1631 2024 1345 1136 845
3 1 21
422 84 100 47 242 456 268 32 467 47 390 115 93 120 64 157 625 48 273 76 113
3 2 13
162 2 318 183 105 164 80 677 168 74 16 63 363
;
%start(lifetest_competing)
%keep(CIF GrayTest HomTests Quartiles)
proc lifetest data=lifetest_competing timelist=182.625 365.25 547.875 730.5 1461 2191.5;
  time days*status(0)/eventcode=1;
  strata disease;
run;
%done()
data _q;
  set lifetest_competing;
  quarter=ceil(days/91);
run;
%keep(CIF)
proc lifetest data=_q error=delta timelist=100 400 2000;
  time days*status(0)/eventcode=1;
  strata disease;
run;
%done(days delta 1)
%keep(CIF)
proc lifetest data=_q error=aalen timelist=100 400 2000;
  time days*status(0)/eventcode=1;
  strata disease;
run;
%done(days aalen 1)
%keep(CIF)
proc lifetest data=_q error=aalen timelist=100 400 2000;
  time days*status(0)/eventcode=2;
  strata disease;
run;
%done(days aalen 2)
%keep(CIF)
proc lifetest data=_q error=aalen timelist=1 5 20;
  time quarter*status(0)/eventcode=1;
  strata disease;
run;
%done(quarter aalen 1)
%keep(CIF)
proc lifetest data=_q error=aalen timelist=1 5 20;
  time quarter*status(0)/eventcode=2;
  strata disease;
run;
%done(quarter aalen 2)
%keep(CIF)
proc lifetest data=_q error=delta timelist=1 5 20;
  time quarter*status(0)/eventcode=1;
  strata disease;
run;
%done(quarter delta 1)
%keep(CIF)
proc lifetest data=_q error=delta timelist=1 5 20;
  time quarter*status(0)/eventcode=2;
  strata disease;
run;
%done(quarter delta 2)
%keep(GrayTest)
proc lifetest data=_q;
  time quarter*status(0)/eventcode=1;
  strata disease;
run;
%done(gray quarter 1)
%keep(GrayTest)
proc lifetest data=_q;
  time quarter*status(0)/eventcode=2;
  strata disease;
run;
%done(gray quarter 2)
%keep(GrayTest)
proc lifetest data=_q;
  time days*status(0)/eventcode=2;
  strata disease;
run;
%done(gray days 2)
%show
