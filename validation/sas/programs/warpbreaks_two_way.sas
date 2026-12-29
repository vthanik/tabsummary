/* warpbreaks_two_way. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data warpbreaks_two_way;
  do wool='A','B';
  do tension='L','M','H';
  do i=1 to 9;
  input breaks @@;
  output; end; end; end;
  drop i;
datalines;
26 30 54 25 70 52 51 26 67 18 21 29 17 12 18 35 30 36 36 21 24 18 10 43 28 15 26 27 14 29 19 29 31 41 20 44 42 26 19 16 39 28 21 39 29 20 21 24 17 13 15 15 16 28
;
%start(warpbreaks_two_way)
%keep(ParameterEstimates ModelANOVA)
proc glm data=warpbreaks_two_way;
  class wool(ref='A') tension(ref='L');
  model breaks=wool tension / solution ss3;
run;
quit;
%done()
%show
