clc;                % Clear command window
clear;              % Clear workspace variables
close all;          % Close all figures

%% Scalar variables and arithmetic operation
a = 1.2;
b = 2.3;
c = 4.5;
d = 4;
y = a^3 + sqrt(b*d) - 4*c;

%% Vector definition
x = [1 3 4];        % Row vector
z = [4; 5; 6];      % Column vector

%% Matrix definition
A = [1 2 3; 4 5 6; 7 8 9];
B = [4 5 6; 7 8 9; 10 11 12];

%% Matrix operations
C = A * B;          % Matrix multiplication
D = A + B;          % Matrix addition
E = A .* B;         % Element-wise multiplication

% Special matrices
Z = zeros(4,5);     
O = ones(4,5);      
T = ones(4,5) * 10; 

%% Time and index definitions
t  = -10:0.01:10;   % Continuous-time
t0 = 0:0.01:10;
n  = -10:10;        % Discrete-time

%% Sine and Cosine signals (continuous)
subplot(3,3,1);
plot(t, sin(2*pi*t), t, cos(2*pi*t));
title('Sine and Cosine Signals');
grid on;

%% Unit impulse signal (discrete)
subplot(3,3,2);
imp = (n == 0);
stem(n, imp, 'filled');
title('Unit Impulse Signal');
grid on;

%% Unit step signal (discrete)
subplot(3,3,3);
u_n = double(n >= 0);
stem(n, u_n, 'filled');
title('Unit Step Signal');
grid on;

%% Ramp signal (discrete)
subplot(3,3,4);
r_n = n .* (n >= 0);
stem(n, r_n, 'filled');
title('Ramp Signal');
grid on;

%% Signum signal (discrete)
subplot(3,3,5);
stem(n, sign(n), 'filled');
title('Signum Signal');
grid on;

%% Sinc signal (continuous)
subplot(3,3,6);
plot(t, sinc(t));
title('Sinc Signal');
grid on;

%% Exponential signals (continuous)
subplot(3,3,7);
plot(t0, exp(0.5*t0), t0, exp(-0.5*t0));
title('Exponential Signals');
grid on;

%% Rectangular signal (continuous)
subplot(3,3,8);
rect = double(abs(t) <= 2);
plot(t, rect);
title('Rectangular Signal');
grid on;

%% Triangular signal (continuous)
subplot(3,3,9);
tri = max(1 - abs(t)/3, 0);
plot(t, tri);
title('Triangular Signal');
grid on;

%% ---------------- SOUND & NOISE GENERATION ----------------

Fs = 8192;                  % Sampling frequency
ts = 0:1/Fs:1;              % Time for sound signal

% Cosine sound signal
xsound = cos(2*pi*400*ts);
soundsc(xsound, Fs);
pause(2);

% Gaussian noise sound
noise = randn(Fs,1);
soundsc(noise, Fs);
