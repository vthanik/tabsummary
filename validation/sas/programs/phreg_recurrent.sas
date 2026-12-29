/* phreg_recurrent. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data phreg_recurrent;
  input treatment number size _fu _e1-_e4 @@;
  patient=_n_;
  array _e _e1-_e4;
  start=0;
  do visit=1 to 4;
  event=(_e(visit)>.);
  stop=coalesce(_e(visit),_fu);
  output;
  start=stop; end;
  drop _:;
datalines;
1 1 1 0 . . . . 1 1 3 1 . . . . 1 2 1 4 . . . . 1 1 1 7 . . . . 1 5 1 10 . . . . 1 4 1 10 6 . . . 1 1 1 14 . . . . 1 1 1 18 . . . . 1 1 3 18 5 . . . 1 1 1 18 12 16 . . 1 3 3 23 . . . . 1 1 3 23 10 15 . . 1 1 1 23 3 16 23 . 1 3 1 23 3 9 21 . 1 2 3 24 7 10 16 24 1 1 1 25 3 15 25 . 1 1 2 26 . . . . 1 8 1 26 1 . . . 1 1 4 26 2 26 . . 1 1 2 28 25 . . . 1 1 4 29 . . . . 1 1 2 29 . . . . 1 4 1 29 . . . . 1 1 6 30 28 30 . . 1 1 5 30 2 17 22 . 1 2 1 12 3 6 8 12 1 1 3 31 12 15 24 . 1 1 2 32 . . . . 1 2 1 34 . . . . 1 2 1 36 . . . . 1 3 1 36 29 . . . 1 1 2 37 . . . . 1 4 1 24 9 17 22 24 1 5 1 29 16 19 23 29 1 1 2 41 . . . . 1 1 1 43 3 . . . 1 2 6 43 6 . . . 1 2 1 44 3 6 9 . 1 1 1 26 9 11 20 26 1 1 1 48 18 . . . 1 1 3 49 . . . . 1 3 1 51 35 . . . 1 1 7 53 17 . . . 1 3 1 51 3 15 46 51 1 1 1 59 . . . . 1 3 2 30 2 15 24 30 1 1 3 27 5 14 19 27 1 2 3 13 2 8 12 13 2 1 3 1 . . . . 2 1 1 1 . . . . 2 8 1 5 5 . . . 2 1 2 9 . . . . 2 1 1 10 . . . . 2 1 1 13 . . . . 2 2 6 14 3 . . . 2 5 3 7 1 3 5 7 2 5 1 18 . . . . 2 1 3 18 17 . . . 2 5 1 19 2 . . . 2 1 1 21 17 19 . . 2 1 1 22 . . . . 2 1 3 25 . . . . 2 1 5 25 . . . . 2 1 1 25 . . . . 2 1 1 26 6 12 13 . 2 1 1 27 6 . . . 2 2 1 29 2 . . . 2 8 3 36 26 35 . . 2 1 1 38 . . . . 2 1 1 32 22 23 27 32 2 6 1 27 4 16 23 27 2 3 1 40 24 26 29 40 2 3 2 41 . . . . 2 1 1 41 . . . . 2 1 1 43 1 27 . . 2 1 1 44 . . . . 2 6 1 27 2 20 23 27 2 1 2 45 . . . . 2 1 4 46 2 . . . 2 1 4 46 . . . . 2 3 3 49 . . . . 2 1 1 50 . . . . 2 4 1 50 4 24 47 . 2 3 4 54 . . . . 2 2 1 54 38 . . . 2 1 3 59 . . . .
;
%start(phreg_recurrent)
data _g;
  set phreg_recurrent;
  where start<stop;
  gap=stop-start;
  array t t1-t4;
  array u u1-u4;
  array s s1-s4;
  do i=1 to 4;
  t(i)=treatment*(visit=i);
  u(i)=number*(visit=i);
  s(i)=size*(visit=i); end;
run;
%keep(ParameterEstimates)
proc phreg data=_g;
  model (start,stop)*event(0)=treatment number size / ;
run;
%done()
%keep(ParameterEstimates)
proc phreg data=_g covs(aggregate);
  model (start,stop)*event(0)=treatment number size / ;
  id patient;
run;
%done(robust )
%keep(ParameterEstimates)
proc phreg data=_g;
  model gap*event(0)=t1-t4 u1-u4 s1-s4 / ;
  strata visit;
run;
%done(gap )
%keep(ParameterEstimates)
proc phreg data=_g;
  model (start,stop)*event(0)=treatment number size / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%keep(ParameterEstimates)
proc phreg data=_g covs(aggregate);
  model (start,stop)*event(0)=treatment number size / gconv=1e-20 xconv=1e-13 maxiter=60;
  id patient;
run;
%done(robust tight)
%keep(ParameterEstimates)
proc phreg data=_g;
  model gap*event(0)=t1-t4 u1-u4 s1-s4 / gconv=1e-20 xconv=1e-13 maxiter=60;
  strata visit;
run;
%done(gap tight)
%show
