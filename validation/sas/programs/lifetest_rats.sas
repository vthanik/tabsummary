/* lifetest_rats. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data lifetest_rats;
  input days died treatment sex $ @@;
datalines;
179 1 1 F 378 0 1 M 256 1 1 F 355 1 1 M 262 1 1 M 319 1 1 M 256 1 1 F 256 1 1 M 255 1 1 M 171 1 1 F 224 0 1 F 325 1 1 M 225 1 1 F 325 1 1 M 287 1 1 M 217 1 1 F 319 1 1 M 255 1 1 F 264 1 1 M 256 1 1 F 237 0 0 F 291 1 0 M 156 1 0 F 323 1 0 M 270 1 0 M 253 1 0 M 257 1 0 M 206 1 0 F 242 1 0 M 206 1 0 F 157 1 0 F 237 1 0 M 249 1 0 M 211 1 0 F 180 1 0 F 229 1 0 F 226 1 0 F 234 1 0 F 268 0 0 M 209 1 0 F
;
%start(lifetest_rats)
%keep(ProductLimitEstimates Quartiles Means CensoredSummary HomTests)
proc lifetest data=lifetest_rats;
  time days*died(0);
  strata treatment;
run;
%done()
%keep(HomTests)
proc lifetest data=lifetest_rats;
  time days*died(0);
  strata sex / group=treatment;
run;
%done(strata sex)
%keep(HomTests)
proc lifetest data=lifetest_rats;
  time days*died(0);
  strata treatment / test=(peto modpeto tarone fleming(1,0) fleming(0,1));
run;
%done(other tests)
%show
