options nodate nonumber ls=200 nomprint; ods graphics off; ods noproctitle;

/* The helpers of the programs beside this file. Run it first.
   %start  names the example and prints how many numbers the data have, with their
           sum and sum of squares, to see that no number was typed wrongly
   %keep   names the tables of the next procedure
   %done   writes these tables to work.res under the name of a step
   %show   prints work.res: example|step|table|row|[words of the row]|column|number
   Every number has all its digits. */
%macro lines(ds,tab,step); data _x(keep=line); length line $500; _zz=.; _zc=' '; set &ds;
array _c _character_; array _n _numeric_; length _key $400 _v $32;
_key=' '; do _j=1 to dim(_c); _v=vname(_c(_j)); if _v not in ('line','_zc','_Proc_') and _c(_j) ne ' ' then _key=catx(',',_key,cats(_v,':',vvalue(_c(_j)))); end;
do _j=1 to dim(_n); _v=vname(_n(_j)); if _v not in ('_zz','_Run_') and _n(_j) ne . then do;
line=catx('|',"&ex","&step","&tab",put(_n_,5.-l),cats('[',_key,']'),_v,put(_n(_j),best32.-l)); output; end; end; run;
proc append base=work.res data=_x force; run; %mend;

%macro start(name,data=&name); %global ex; %let ex=&name; ods exclude all;
proc means data=&data n sum uss stackodsoutput; var _numeric_; ods output Summary=_s; run; %lines(_s,data,data) %mend;

%macro keep(list); %global tabs; %let tabs=&list;
ods output %do i=1 %to %sysfunc(countw(&list,%str( ))); %scan(&list,&i,%str( ))(persist=proc)=_t&i %end; ; %mend;

%macro done(step); %local i t; ods output close;
%do i=1 %to %sysfunc(countw(&tabs,%str( ))); %let t=%scan(&tabs,&i,%str( ));
%if %sysfunc(exist(_t&i)) %then %do; %lines(_t&i,&t,&step) proc delete data=_t&i; run; %end; %end; %mend;

%macro show; ods select all; proc print data=work.res noobs; run; proc delete data=work.res; run; %mend;
