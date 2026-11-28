'use client';
import { useEffect, useRef, useState } from 'react';
import type { StreetImage } from './street-providers';

// Loaded only for a provider-declared equirectangular 360° photograph. No synthetic imagery.
export function StreetPanorama({ image }: { image: StreetImage }) {
  const host = useRef<HTMLDivElement>(null);
  const controls = useRef<{ reset: () => void } | null>(null);
  const [status, setStatus] = useState('Loading the processed 2048px panorama…');
  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    void import('three')
      .then((T) => {
        if (disposed || !host.current) return;
        const element = host.current;
        const renderer = new T.WebGLRenderer({ antialias: false, powerPreference: 'low-power' });
        renderer.setPixelRatio(1);
        element.append(renderer.domElement);
        const scene = new T.Scene();
        const camera = new T.PerspectiveCamera(75, 1, 0.1, 100);
        const geometry = new T.SphereGeometry(10, 48, 24);
        geometry.scale(-1, 1, 1);
        const material = new T.MeshBasicMaterial();
        scene.add(new T.Mesh(geometry, material));
        let yaw = 0,
          pitch = 0;
        const draw = () => {
          if (disposed) return;
          const phi = T.MathUtils.degToRad(90 - pitch),
            theta = T.MathUtils.degToRad(yaw);
          camera.lookAt(Math.sin(phi) * Math.cos(theta), Math.cos(phi), Math.sin(phi) * Math.sin(theta));
          renderer.render(scene, camera);
          element.dataset.yaw = yaw.toFixed(1);
        };
        const resize = () => {
          renderer.setSize(Math.max(1, element.clientWidth), Math.max(1, element.clientHeight));
          camera.aspect = Math.max(1, element.clientWidth) / Math.max(1, element.clientHeight);
          camera.updateProjectionMatrix();
          draw();
        };
        const observer = new ResizeObserver(resize);
        observer.observe(element);
        resize();
        let texture: import('three').Texture | undefined;
        const loader = new T.TextureLoader();
        loader.setCrossOrigin('anonymous');
        loader.load(
          image.image_url!,
          (loaded) => {
            if (disposed) {
              loaded.dispose();
              return;
            }
            texture = loaded;
            material.map = texture;
            material.needsUpdate = true;
            setStatus('');
            element.dataset.loaded = 'true';
            draw();
          },
          undefined,
          () => {
            if (!disposed)
              setStatus('The panorama could not be loaded. Try another provider or use the geographic map.');
          }
        );
        let pointer: { x: number; y: number } | null = null;
        const down = (e: PointerEvent) => {
          pointer = { x: e.clientX, y: e.clientY };
          element.setPointerCapture(e.pointerId);
          element.focus();
        };
        const move = (e: PointerEvent) => {
          if (!pointer) return;
          yaw -= (e.clientX - pointer.x) * 0.18;
          pitch = Math.max(-85, Math.min(85, pitch + (e.clientY - pointer.y) * 0.18));
          pointer = { x: e.clientX, y: e.clientY };
          draw();
        };
        const up = () => {
          pointer = null;
        };
        const wheel = (e: WheelEvent) => {
          e.preventDefault();
          camera.fov = Math.max(35, Math.min(100, camera.fov + e.deltaY * 0.03));
          camera.updateProjectionMatrix();
          draw();
        };
        const keys = (e: KeyboardEvent) => {
          if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '-'].includes(e.key)) return;
          e.preventDefault();
          e.stopPropagation();
          if (e.key === 'ArrowLeft') yaw -= 5;
          if (e.key === 'ArrowRight') yaw += 5;
          if (e.key === 'ArrowUp') pitch = Math.min(85, pitch + 5);
          if (e.key === 'ArrowDown') pitch = Math.max(-85, pitch - 5);
          if (e.key === '+') camera.fov = Math.max(35, camera.fov - 5);
          if (e.key === '-') camera.fov = Math.min(100, camera.fov + 5);
          camera.updateProjectionMatrix();
          draw();
        };
        element.addEventListener('pointerdown', down);
        element.addEventListener('pointermove', move);
        element.addEventListener('pointerup', up);
        element.addEventListener('pointercancel', up);
        element.addEventListener('wheel', wheel, { passive: false });
        element.addEventListener('keydown', keys);
        controls.current = {
          reset: () => {
            yaw = 0;
            pitch = 0;
            camera.fov = 75;
            camera.updateProjectionMatrix();
            draw();
          },
        };
        cleanup = () => {
          observer.disconnect();
          element.removeEventListener('pointerdown', down);
          element.removeEventListener('pointermove', move);
          element.removeEventListener('pointerup', up);
          element.removeEventListener('pointercancel', up);
          element.removeEventListener('wheel', wheel);
          element.removeEventListener('keydown', keys);
          texture?.dispose();
          material.dispose();
          geometry.dispose();
          renderer.dispose();
          renderer.forceContextLoss();
          renderer.domElement.remove();
          controls.current = null;
        };
      })
      .catch(() => {
        if (!disposed) setStatus('Interactive panorama unavailable. The geographic map remains usable.');
      });
    return () => {
      disposed = true;
      cleanup();
    };
  }, [image.id, image.image_url]);
  return (
    <div className="street-interactive-viewer">
      <div
        ref={host}
        className="street-panorama-canvas"
        tabIndex={0}
        aria-label="Interactive 360 degree panorama. Drag to look around; arrow keys rotate; plus and minus zoom."
      />
      <button className="street-reset-direction" onClick={() => controls.current?.reset()}>
        Reset view
      </button>
      <span className="street-photo-kind">
        360° photograph · drag to look around. View rotation is relative; geographic alignment is not
        calibrated.
      </span>
      {status && (
        <p className="street-viewer-error" role="status">
          {status}
        </p>
      )}
    </div>
  );
}
