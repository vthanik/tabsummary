/* lung_survival. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data lung_survival;
  input sex n;
  do _i=1 to n;
  input time age @;
  status=(time>0);
  time=abs(time);
  output; end;
  input;
  drop n _i;
datalines;
1 138
306 74 455 68 -1010 56 210 57 883 60 -1022 74 218 53 166 61 170 57 71 60 567 57 144 67 613 70 707 63 88 57 301 67 624 50 371 58 394 72 574 60 118 70 390 53 12 74 26 73 533 48 53 61 814 65 93 74 460 70 583 68 303 74 519 63 643 74 189 63 53 68 246 58 689 59 65 62 132 57 223 48 175 73 163 69 65 68 428 68 230 67 -840 63 11 74 132 40 11 81 176 73 791 59 95 55 -196 42 -806 44 284 71 147 61 163 72 655 63 239 70 88 66 30 72 179 69 310 71 477 64 364 56 107 63 177 59 156 66 11 67 429 55 15 69 181 44 283 80 13 76 212 49 524 68 288 66 363 80 442 75 54 72 558 70 207 66 92 50 60 64 202 53 353 47 267 67 387 56 457 54 337 56 -404 74 222 76 -458 57 353 71 163 54 31 82 229 70 -444 60 156 55 329 69 291 62 179 63 -292 69 142 63 -413 64 320 46 181 61 285 65 -301 61 197 56 -303 53 180 56 -300 60 -284 39 -259 58 110 64 286 53 270 72 81 52 131 50 -225 64 269 71 -225 70 -279 64 135 60 59 73 105 62 -237 69 -221 67 -185 69 13 65 -222 65 183 76 -197 67 116 76 -188 77 -191 39 -174 66
2 90
310 68 361 71 654 68 728 68 61 56 81 49 520 70 473 69 107 60 122 62 -965 66 731 64 153 73 433 59 145 60 95 76 765 50 735 72 5 65 687 58 345 64 444 75 60 65 208 67 -821 64 305 48 226 53 426 71 705 51 363 56 167 44 641 62 -740 44 245 57 -588 69 166 70 -559 58 450 69 -529 54 351 75 201 75 524 54 199 60 550 69 -551 77 -543 48 293 59 -511 55 -511 74 371 58 201 73 62 65 -356 53 340 59 -315 62 182 53 -364 68 -376 56 -384 62 268 44 -266 57 194 60 348 58 -382 43 -296 59 186 55 145 53 -269 74 350 66 -272 65 -292 51 -332 45 285 72 -243 63 -276 52 79 64 -240 63 -202 50 -235 63 -224 55 239 50 -173 59 -252 60 -92 64 -192 41 -211 70 -175 57 -203 71 -105 75 -177 58
;
%start(lung_survival)
%keep(ParameterEstimates)
proc phreg data=lung_survival zph;
  model time*status(0)=age sex / ties=efron risklimits gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%keep(ProductLimitEstimates Quartiles HomTests)
proc lifetest data=lung_survival timelist=365 conftype=log;
  time time*status(0);
  strata sex / test=(logrank fleming(1,0) peto);
run;
%done()
%keep(ParameterEstimates)
proc phreg data=lung_survival zph;
  model time*status(0)=age sex / ties=efron risklimits ;
run;
%done()
%keep(zphTest)
proc phreg data=lung_survival zph;
  model time*status(0)=age sex / ties=efron;
run;
%done()
%keep(zphTest)
proc phreg data=lung_survival zph(transform=km);
  model time*status(0)=age sex / ties=efron;
run;
%done(km)
%keep(Quartiles)
proc lifetest data=lung_survival conftype=log;
  time time*status(0);
  strata sex;
run;
%done(log)
%keep(Quartiles)
proc lifetest data=lung_survival conftype=loglog;
  time time*status(0);
  strata sex;
run;
%done(loglog)
%show
