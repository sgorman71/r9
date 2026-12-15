package io.github.sgorman71.rgblab;

import android.content.Context;
import android.graphics.*;
import android.view.MotionEvent;
import android.view.View;

final class Wheel extends View {
    interface Pick { void update(float hue, float saturation, boolean released); }
    private final Pick pick;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private Shader disc;
    private float cx, cy, radius, hue, saturation, brightness = 1;
    private final float density;

    Wheel(Context context, Pick pick) {
        super(context);
        this.pick = pick;
        density = getResources().getDisplayMetrics().density;
        setContentDescription("Hue and saturation wheel. Drag or use the RGB sliders below.");
    }

    void set(float h, float s, float v) {
        hue = h;
        saturation = s;
        brightness = v;
        invalidate();
    }

    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        cx = w/2f;
        cy = h/2f;
        radius = Math.max(1, Math.min(cx,cy) - density*9);
        int[] hues = {Color.RED,Color.YELLOW,Color.GREEN,Color.CYAN,Color.BLUE,Color.MAGENTA,Color.RED};
        disc = new ComposeShader(new SweepGradient(cx,cy,hues,null),
            new RadialGradient(cx,cy,radius,Color.WHITE,0x00ffffff,Shader.TileMode.CLAMP),
            PorterDuff.Mode.SRC_OVER);
    }

    @Override protected void onDraw(Canvas canvas) {
        paint.setStyle(Paint.Style.FILL);
        paint.setColor(Color.WHITE);
        paint.setShader(disc);
        canvas.drawCircle(cx,cy,radius,paint);
        paint.setShader(null);
        paint.setColor(Color.argb(Math.round((1-brightness)*255),0,0,0));
        canvas.drawCircle(cx,cy,radius,paint);
        float x = cx + (float)Math.cos(Math.toRadians(hue))*saturation*radius;
        float y = cy + (float)Math.sin(Math.toRadians(hue))*saturation*radius;
        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(4*density);
        paint.setColor(Color.BLACK);
        canvas.drawCircle(x,y,7*density,paint);
        paint.setStrokeWidth(2*density);
        paint.setColor(Color.WHITE);
        canvas.drawCircle(x,y,7*density,paint);
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        float x = event.getX()-cx, y = event.getY()-cy;
        float distance = (float)Math.hypot(x,y);
        int action = event.getActionMasked();
        if (action == MotionEvent.ACTION_DOWN && distance > radius+8*density) return false;
        boolean released = action == MotionEvent.ACTION_UP;
        getParent().requestDisallowInterceptTouchEvent(!released && action != MotionEvent.ACTION_CANCEL);
        if (action == MotionEvent.ACTION_CANCEL) return true;
        if (released) performClick();
        pick.update((float)(Math.toDegrees(Math.atan2(y,x))+360)%360,
                    Math.min(1,distance/radius),released);
        return true;
    }

    @Override public boolean performClick() {
        super.performClick();
        return true;
    }
}
