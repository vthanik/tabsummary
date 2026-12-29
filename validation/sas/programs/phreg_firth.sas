/* phreg_firth. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data phreg_firth;
  input time log_bun hgb @@;
  died=(time>0);
  time=abs(time);
  contrived=(time<=65);
datalines;
1.25 2.2175 9.4 1.25 1.9395 12 2 1.5185 9.8 2 1.7482 11.3 2 1.301 5.1 3 1.5441 6.7 5 2.2355 10.1 5 1.6812 6.5 6 1.3617 9 6 2.1139 10.2 6 1.1139 9.7 6 1.415 10.4 7 1.9777 9.5 7 1.0414 5.1 7 1.1761 11.4 9 1.7243 8.2 11 1.1139 14 11 1.2304 12 11 1.301 13.2 11 1.5682 7.5 11 1.0792 9.6 13 0.7782 5.5 14 1.3979 14.6 15 1.6021 10.6 16 1.3424 9 16 1.3222 8.8 17 1.2304 10 17 1.5911 11.2 18 1.4472 7.5 19 1.0792 14.4 19 1.2553 7.5 24 1.301 14.6 25 1 12.4 26 1.2304 11.2 32 1.3222 10.6 35 1.1139 7 37 1.6021 11 41 1 10.2 41 1.1461 5 51 1.5682 7.7 52 1 10.1 54 1.2553 9 58 1.2041 12.1 66 1.4472 6.6 67 1.3222 12.8 88 1.1761 10.6 89 1.3222 14 92 1.4314 11 -4 1.9542 10.2 -4 1.9243 10 -7 1.1139 12.4 -7 1.5315 10.2 -8 1.0792 9.9 -12 1.1461 11.6 -11 1.6128 14 -12 1.3979 8.8 -13 1.6628 4.9 -16 1.1461 13 -19 1.3222 13 -19 1.3222 10.8 -28 1.2304 7.3 -41 1.7559 12.8 -53 1.1139 12 -57 1.2553 12.5 -77 1.0792 14
;
%start(phreg_firth)
%keep(ParameterEstimates)
proc phreg data=phreg_firth;
  model time*died(0)=log_bun hgb contrived / firth risklimits=pl ;
run;
%done()
%keep(ParameterEstimates)
proc phreg data=phreg_firth;
  model time*died(0)=log_bun hgb contrived / firth risklimits=pl gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%show
