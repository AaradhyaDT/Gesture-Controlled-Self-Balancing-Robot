SBR Self balance sim.m :


clc; clear; close all;

%% ===== Physical Parameters (Simplified Model) =====
g = 9.81;          % gravity (m/s^2)
L = 0.15;          % COM height (m)
m = 1.0;           % body mass (kg)
I = m*L^2;         % moment of inertia (approx)

%% ===== Control Gains (MATLAB-scaled) =====
Kp = 2.0;
Ki = 0.1;
Kd = 0.3;
Kff = 0.2;

%% ===== Simulation Settings =====
dt = 0.001;
T  = 3;
t  = 0:dt:T;

theta     = zeros(size(t));   % angle (rad)
theta_dot = zeros(size(t));   % angular velocity
integral  = 0;

theta(1) = deg2rad(1);        % small initial tilt

%% ===== Motor Limits =====
u_max = 8;    % max torque (N·m, normalized)

%% ===== Simulation Loop =====
for k = 1:length(t)-1

    % Error
    error = theta(k);

    % PID terms
    integral = integral + error*dt;
    integral = max(min(integral, 5), -5);   % anti-windup

    derivative = theta_dot(k);

    % Control law
    u = Kp*error + Ki*integral + Kd*derivative + Kff*theta_dot(k);

    % Actuator saturation
    u = max(min(u, u_max), -u_max);

    % Inverted pendulum dynamics
    theta_ddot = (m*g*L*sin(theta(k)) - u) / I;

    % Integrate
    theta_dot(k+1) = theta_dot(k) + theta_ddot*dt;
    theta(k+1)     = theta(k) + theta_dot(k+1)*dt;
end

%% ===== Plot =====
figure;
plot(t, rad2deg(theta), 'LineWidth', 1.5);
grid on;
xlabel('Time (s)');
ylabel('Tilt Angle (deg)');
title('Self-Balancing Robot – PID + Feed Forward');


===============================================================================================

