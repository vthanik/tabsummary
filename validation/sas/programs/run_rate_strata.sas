/* run_rate_strata. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_rate_strata;
  do stratum=1 to 4;
  do arm=1 to 2;
  input events years @@;
  output; end; end;
datalines;
8 90 3 85 20 220 9 210 0 14 2 21 5 33.5 5 60
;
%start(run_rate_strata)
%keep(StrataEffect Effect StdRate)
proc stdrate data=run_rate_strata method=mh stat=rate effect=diff;
  population group=arm event=events total=years;
  strata stratum / effect;
run;
%done(difference)
%keep(StrataEffect Effect StdRate)
proc stdrate data=run_rate_strata method=mh stat=rate effect=ratio;
  population group=arm event=events total=years;
  strata stratum / effect;
run;
%done(ratio)
%show
