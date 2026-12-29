/* stdrate_two_states. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data stdrate_two_states;
  length state $7 sex $6 age $5;
  input state sex age events years @@;
datalines;
Alaska Male 00-14 37 81205 Alaska Male 15-34 68 93662 Alaska Male 35-54 206 108615 Alaska Male 55-74 369 35139 Alaska Male 75+ 556 5491
Alaska Female 00-14 78 77203 Alaska Female 15-34 181 85412 Alaska Female 35-54 395 100386 Alaska Female 55-74 555 32118 Alaska Female 75+ 479 7701
Florida Male 00-14 1189 1505889 Florida Male 15-34 2962 1972157 Florida Male 35-54 10279 2197912 Florida Male 55-74 26354 1383533 Florida Male 75+ 42443 554632
Florida Female 00-14 906 1445831 Florida Female 15-34 1234 1870430 Florida Female 35-54 5630 2246737 Florida Female 55-74 18309 1612270 Florida Female 75+ 53489 868838
;
%start(stdrate_two_states)
%keep(StrataStats StrataEffect Effect StdRate)
proc stdrate data=stdrate_two_states method=mh stat=rate(mult=1000) effect=ratio plots=none;
  population group=state event=events total=years;
  strata sex age / order=data stats effect;
run;
%done()
%show
