clc; clear; close all;

%% ================================================================
%  Gesture-Controlled Self-Balancing Robot — MATLAB Simulation
%  Faithful model of SBR_7.ino (firmware V6.9)
%
%  Every constant, gain, and algorithm below is taken directly from
%  the firmware. Comments cite the relevant firmware line/section.
%  No DC-motor model — stepper behaviour is captured via the
%  nonlinear asymptotic step-rate mapping used in the firmware.
%% ================================================================


%% ?? PHYSICAL PARAMETERS ?????????????????????????????????????????
g = 9.81;

% Mass distribution (kg, m from wheel axle)
m_body = 2.20;  h_body = 0.21;
m_batt = 0.20;  h_batt = 0.07;
m_ctrl = 0.08;  h_ctrl = 0.10;

m = m_body + m_batt + m_ctrl;
L = (m_body*h_body + m_batt*h_batt + m_ctrl*h_ctrl) / m;
I = m_body*h_body^2 + m_batt*h_batt^2 + m_ctrl*h_ctrl^2;

r_wheel = 0.033;


%% ?? FIRMWARE PID GAINS (SBR_7.ino lines 71–73) ??????????????????
pid_p_gain = 16.4832;
pid_i_gain = 0.8;
pid_d_gain = 45;

speed_m          = 1000;
max_target_speed = 1500;
pickup           = 0.009;


%% ?? STEPPER SCALING ??????????????????????????????????????????????
step_to_rads = (2 * pi * r_wheel) / speed_m;


%% ?? V6.9 DIFFERENTIAL RAMP (lines 92–98) ????????????????????????
turning_speed  = 400;
spin_speed     = 600;
diff_ramp_step = 15;
i_bleed_factor = 0.95;


%% ?? COMPLEMENTARY FILTER (line 245) ?????????????????????????????
alpha = 0.9996;


%% ?? SENSOR NOISE ?????????????????????????????????????????????????
angle_noise = 0.002;
gyro_noise  = 0.003;


%% ?? FALL LIMIT (line 267) ????????????????????????????????????????
theta_fall = deg2rad(40);


%% ?? SIMULATION SETUP ?????????????????????????????????????????????
dt = 0.004;   % exactly 4 ms — firmware loop_timer += 4000 (line 395)
T  = 10;
t  = 0:dt:T;
N  = length(t);

theta     = zeros(1, N);
theta_dot = zeros(1, N);

angle_gyro_est   = 0;
pid_i_mem        = 0;
pid_last_d_error = 0;
pid_setpoint     = 0;
self_bal_sp      = 0;
pid_output       = 0;
current_diff     = 0;
target_diff      = 0;

pid_out_hist   = zeros(1, N);
left_out_hist  = zeros(1, N);
right_out_hist = zeros(1, N);
diff_hist      = zeros(1, N);
setpoint_hist  = zeros(1, N);

fallen   = false;
theta(1) = deg2rad(5);


%% ?? MAIN LOOP ????????????????????????????????????????????????????
for k = 1:N-1

    % Fall check (firmware line 267)
    if abs(theta(k)) > theta_fall
        fallen = true;
        fprintf('Robot fell at t = %.3f s  (angle = %.1f deg)\n', ...
                t(k), rad2deg(theta(k)));
        theta(k+1:end)          = NaN;
        pid_out_hist(k+1:end)   = NaN;
        left_out_hist(k+1:end)  = NaN;
        right_out_hist(k+1:end) = NaN;
        diff_hist(k+1:end)      = NaN;
        break;
    end

    % Gesture command
    received_byte = get_command(t(k));

    % Sensor model
    angle_acc_est = theta(k) + angle_noise * randn;
    gyro_meas     = theta_dot(k) + gyro_noise * randn;

    % Complementary filter (line 245)
    angle_gyro_est = alpha * (angle_gyro_est + gyro_meas * dt) ...
                   + (1 - alpha) * angle_acc_est;

    % PID (lines 250–265)
    pid_error = angle_gyro_est - self_bal_sp - pid_setpoint;

    if abs(pid_output) > 10
        pid_error = pid_error + pid_output * 0.015;
    end

    pid_i_mem = pid_i_mem + pid_i_gain * pid_error;
    pid_i_mem = max(min(pid_i_mem, speed_m), -speed_m);

    pid_output = pid_p_gain * pid_error ...
               + pid_i_mem ...
               + pid_d_gain * (pid_error - pid_last_d_error);
    pid_output = max(min(pid_output, speed_m), -speed_m);

    pid_last_d_error = pid_error;

    if abs(pid_output) < 5
        pid_output = 0;
    end

    % Motion commands ? pid_setpoint + target_diff (lines 284–330)
    switch received_byte
        case 70  % FORWARD
            if pid_setpoint > -2.5,              pid_setpoint = pid_setpoint - pickup; end
            if pid_output   > -max_target_speed, pid_setpoint = pid_setpoint - pickup; end
            target_diff = 0;
        case 66  % BACKWARD
            if pid_setpoint < 2.5,              pid_setpoint = pid_setpoint + pickup; end
            if pid_output   < max_target_speed, pid_setpoint = pid_setpoint + pickup; end
            target_diff = 0;
        case 76  % TURN LEFT
            target_diff = turning_speed;
        case 82  % TURN RIGHT
            target_diff = -turning_speed;
        case 79  % SPIN CW
            target_diff = -spin_speed;
            if     pid_setpoint >  0.5, pid_setpoint = pid_setpoint - pickup;
            elseif pid_setpoint < -0.5, pid_setpoint = pid_setpoint + pickup;
            else,                       pid_setpoint = 0;
            end
        case 88  % SPIN CCW
            target_diff = spin_speed;
            if     pid_setpoint >  0.5, pid_setpoint = pid_setpoint - pickup;
            elseif pid_setpoint < -0.5, pid_setpoint = pid_setpoint + pickup;
            else,                       pid_setpoint = 0;
            end
        case 83  % STOP
            if     pid_setpoint >  0.5, pid_setpoint = pid_setpoint - pickup;
            elseif pid_setpoint < -0.5, pid_setpoint = pid_setpoint + pickup;
            else,                       pid_setpoint = 0;
            end
            target_diff = 0;
    end

    % V6.9-1: Differential ramp (lines 336–345)
    if current_diff < target_diff
        current_diff = current_diff + diff_ramp_step;
        if current_diff > target_diff, current_diff = target_diff; end
    elseif current_diff > target_diff
        current_diff = current_diff - diff_ramp_step;
        if current_diff < target_diff, current_diff = target_diff; end
    end

    % V6.9-2: Integrator bleed (lines 352–354)
    if target_diff == 0 && abs(current_diff) > 0
        pid_i_mem = pid_i_mem * i_bleed_factor;
    end

    % Apply differential + clamp (lines 357–362)
    pid_out_left  = max(min(pid_output - current_diff, speed_m), -speed_m);
    pid_out_right = max(min(pid_output + current_diff, speed_m), -speed_m);

    % Self-balance trim (lines 365–368)
    if abs(pid_setpoint) < 0.01
        if pid_output < 0, self_bal_sp = self_bal_sp + 0.0015; end
        if pid_output > 0, self_bal_sp = self_bal_sp - 0.0015; end
    end

    % Stepper nonlinear mapping (lines 373–389)
    left_motor  = stepper_map(pid_out_left,  speed_m);
    right_motor = stepper_map(pid_out_right, speed_m);

    % Physical dynamics
    omega_avg  = ((left_motor + right_motor) / 2) / speed_m * step_to_rads;
    drive_gain = 2 * m * g * L / speed_m;
    tau_drive  = omega_avg * speed_m * drive_gain;

    disturbance = 0.15 * sin(2 * pi * 0.5 * t(k));

    theta_ddot     = (m * g * L * theta(k) - tau_drive + disturbance) / I;
    theta_dot(k+1) = theta_dot(k) + theta_ddot * dt;
    theta(k+1)     = theta(k)     + theta_dot(k+1) * dt;

    % Log
    pid_out_hist(k)   = pid_output;
    left_out_hist(k)  = left_motor;
    right_out_hist(k) = right_motor;
    diff_hist(k)      = current_diff;
    setpoint_hist(k)  = pid_setpoint;

end


%% ?? PERFORMANCE METRICS ??????????????????????????????????????????
valid     = ~isnan(theta);
theta_deg = rad2deg(theta);

fprintf('\n===== PERFORMANCE (V6.9 faithful model) =====\n');
fprintf('Peak tilt     : %.2f deg\n',  max(abs(theta_deg(valid))));
fprintf('Energy (PID2) : %.1f  (arb)\n', sum(pid_out_hist(valid).^2) * dt);
settle_idx = find(abs(theta_deg) < 1.0, 1);
if ~isempty(settle_idx)
    fprintf('Settle < 1 deg: t = %.3f s\n', t(settle_idx));
else
    fprintf('Settle < 1 deg: not reached\n');
end
fprintf('Status        : %s\n', ternary(fallen, 'FELL', 'STABLE'));


%% ?? PLOTS ????????????????????????????????????????????????????????
figure('Color','w','Name','SBR V6.9 — Faithful Simulation');

cmd_colors = containers.Map( ...
    {70,66,76,82,79,88,83}, ...
    {[0.8 1 0.8],[1 0.85 0.85],[0.85 0.85 1], ...
     [1 0.95 0.8],[0.9 0.8 1],[0.8 1 1],[0.95 0.95 0.95]});
cmd_labels = containers.Map( ...
    {70,66,76,82,79,88,83}, {'F','B','L','R','CW','CCW','S'});

% Subplot 1 — Tilt angle
subplot(4,1,1);
plot(t, theta_deg, 'b', 'LineWidth', 1.5); hold on;
yline( 40, 'r--', 'LineWidth', 1);
yline(-40, 'r--', 'LineWidth', 1);
yline(0,   'k:',  'LineWidth', 0.5);
shade_commands(t, N, cmd_colors, cmd_labels);
ylabel('Angle (deg)'); title('Tilt angle'); ylim([-45 45]); grid on; xlim([0 T]);

% Subplot 2 — Setpoint ramp
subplot(4,1,2);
plot(t, theta_deg,             'b',  'LineWidth', 1.2, 'DisplayName', 'Tilt'); hold on;
plot(t, rad2deg(setpoint_hist),'r--','LineWidth', 1.2, 'DisplayName', 'pid setpoint');
yline(0, 'k:', 'LineWidth', 0.5);
ylabel('deg'); title('Tilt vs pid\_setpoint ramp');
legend('Location','northeast','FontSize',8); grid on; xlim([0 T]);

% Subplot 3 — PID output + differential
subplot(4,1,3);
plot(t, pid_out_hist, 'k',   'LineWidth', 1.2, 'DisplayName', 'PID output'); hold on;
plot(t, diff_hist,    'm--', 'LineWidth', 1.2, 'DisplayName', 'Differential (V6.9)');
yline(0, 'k:', 'LineWidth', 0.5);
ylabel('Throttle units'); title('PID output & differential ramp (V6.9)');
legend('Location','northeast','FontSize',8); grid on; xlim([0 T]);

% Subplot 4 — Motor throttle
subplot(4,1,4);
plot(t, left_out_hist,  'b', 'LineWidth', 1.2, 'DisplayName', 'Left motor'); hold on;
plot(t, right_out_hist, 'r', 'LineWidth', 1.2, 'DisplayName', 'Right motor');
yline(0, 'k:', 'LineWidth', 0.5);
xlabel('Time (s)'); ylabel('Step-rate units');
title('Motor throttle after nonlinear mapping (TIMER2 ISR)');
legend('Location','northeast','FontSize',8); grid on; xlim([0 T]);

if fallen
    sgtitle('SBR V6.9 — Robot Fell', 'Color','r','FontWeight','bold');
else
    sgtitle('SBR V6.9 — Stable (faithful firmware model)','FontWeight','bold');
end


%% ================================================================
%  LOCAL FUNCTIONS — must be at end of script file
%% ================================================================

function cmd = get_command(t_k)
%GET_COMMAND  Returns gesture byte for given time (simulated session).
%   0–2 s   Stop    2–3.5 s  Forward   3.5–5 s  Turn Left
%   5–6 s   Stop    6–7.5 s  Backward  7.5–10 s Stop
    if     t_k < 2.0,  cmd = 83;
    elseif t_k < 3.5,  cmd = 70;
    elseif t_k < 5.0,  cmd = 76;
    elseif t_k < 6.0,  cmd = 83;
    elseif t_k < 7.5,  cmd = 66;
    else               cmd = 83;
    end
end


function motor_val = stepper_map(u, spd_m)
%STEPPER_MAP  Nonlinear asymptotic step-rate mapping (firmware lines 373–389).
    if u > 0
        mapped    = spd_m - (1.0 / (u + 9)) * 5500;
        motor_val = spd_m - mapped;
    elseif u < 0
        mapped    = -spd_m - (1.0 / (u - 9)) * 5500;
        motor_val = -spd_m - mapped;
    else
        motor_val = 0;
    end
end


function shade_commands(t, N, cmd_colors, cmd_labels)
%SHADE_COMMANDS  Draws coloured background bands per gesture command region.
    prev_cmd = get_command(0);
    t_start  = 0;
    for k = 1:N
        cmd_k = get_command(t(k));
        if cmd_k ~= prev_cmd || k == N
            t_end = t(min(k, N));
            patch([t_start t_end t_end t_start], [-45 -45 45 45], ...
                  cmd_colors(prev_cmd), 'FaceAlpha', 0.15, 'EdgeColor', 'none');
            text((t_start + t_end)/2, 38, cmd_labels(prev_cmd), ...
                 'HorizontalAlignment','center','FontSize',8,'Color',[0.3 0.3 0.3]);
            prev_cmd = cmd_k;
            t_start  = t(k);
        end
    end
end


function s = ternary(cond, a, b)
%TERNARY  Returns a if cond is true, b otherwise.
    if cond, s = a; else, s = b; end
end