SBR Self balance sim.m :


clc; clear; close all;

%% ===== Physical Parameters (Real Robot) =====
g = 9.81;          % gravity (m/s^2)
L = 0.21;          % center of mass height (m)
m = 2.1;           % robot mass (kg)
I = m*L^2;         % moment of inertia (kg·m^2)

%% ===== Control Gains (Realistic Scale) =====
Kp = 25;
Ki = 2;
Kd = 5;
Kff = 3;

%% ===== Simulation Settings (Mid-Defense) =====
dt = 0.002;        % 500 Hz
T  = 15;           % seconds
t  = 0:dt:T;

theta     = zeros(size(t));   % angle (rad)
theta_dot = zeros(size(t));   % angular velocity

integral   = 0;
prev_error = 0;

theta(1) = deg2rad(5);        % initial push

%% ===== Actuator Limits =====
u_max = 15;    % motor torque limit

%% ===== Simulation Loop =====
for k = 1:length(t)-1

    % Error
    error = theta(k);

    % PID terms
    integral = integral + error*dt;
    integral = max(min(integral, 3), -3);   % anti-windup

    derivative = (error - prev_error)/dt;

    % Control law
    u = Kp*error + Ki*integral + Kd*derivative ...
        + Kff*theta_dot(k);

    % Saturation
    u = max(min(u, u_max), -u_max);

    % Inverted pendulum dynamics
    theta_ddot = (m*g*L*sin(theta(k)) - u) / I;

    % Integrate
    theta_dot(k+1) = theta_dot(k) + theta_ddot*dt;
    theta(k+1)     = theta(k) + theta_dot(k+1)*dt;

    prev_error = error;
end

%% ===== Plot =====
figure;
plot(t, rad2deg(theta), 'LineWidth', 2);
grid on;
xlabel('Time (s)');
ylabel('Tilt Angle (deg)');
title('Self-Balancing Robot – Realistic PID + Feed Forward');


===============================================================================================

